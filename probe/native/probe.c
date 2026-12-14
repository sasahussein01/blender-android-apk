/* SPDX-License-Identifier: GPL-2.0-or-later
 *
 * Orbit probe: what this phone's Vulkan driver actually offers.
 *
 * Deliberately standalone. It declares the handful of Vulkan structures it needs instead of pulling in
 * headers or volk, loads the system loader and the bundled Turnip driver through libadrenotools, and
 * writes everything it finds into one text report that the activity shows on screen.
 */

#include <dlfcn.h>
#include <jni.h>
#include <stdarg.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/statvfs.h>

#ifdef WITH_ADRENOTOOLS
#  include <adrenotools/driver.h>
#endif

#define MAX_DEVICES 8
#define MAX_EXTENSIONS 512
#define EXT_NAME_SIZE 256
#define REPORT_SIZE (64 * 1024)

typedef struct {
  int sType;
  const void *pNext;
  const char *pApplicationName;
  unsigned applicationVersion;
  const char *pEngineName;
  unsigned engineVersion;
  unsigned apiVersion;
} AppInfo;

typedef struct {
  int sType;
  const void *pNext;
  unsigned flags;
  const AppInfo *pApplicationInfo;
  unsigned enabledLayerCount;
  const char *const *ppEnabledLayerNames;
  unsigned enabledExtensionCount;
  const char *const *ppEnabledExtensionNames;
} InstanceCreateInfo;

typedef struct {
  char extensionName[EXT_NAME_SIZE];
  unsigned specVersion;
} ExtensionProperties;

typedef int (*PFN_createInstance)(const InstanceCreateInfo *, const void *, void **);
typedef int (*PFN_enumerateInstanceVersion)(unsigned *);
typedef int (*PFN_enumeratePhysicalDevices)(void *, unsigned *, void **);
typedef void (*PFN_getPhysicalDeviceProperties)(void *, void *);
typedef int (*PFN_enumerateDeviceExtensionProperties)(void *, const char *, unsigned *, void *);
typedef void (*PFN_destroyInstance)(void *, const void *);
typedef void *(*PFN_getInstanceProcAddr)(void *, const char *);

static const char *REQUIRED_EXTENSIONS[] = {
    "VK_KHR_swapchain",
    "VK_KHR_dynamic_rendering",
    "VK_KHR_timeline_semaphore",
    "VK_KHR_buffer_device_address",
    "VK_KHR_depth_stencil_resolve",
    "VK_KHR_create_renderpass2",
    "VK_KHR_separate_depth_stencil_layouts",
};
static const int REQUIRED_EXTENSION_COUNT =
    (int)(sizeof(REQUIRED_EXTENSIONS) / sizeof(REQUIRED_EXTENSIONS[0]));

static const char *OPTIONAL_EXTENSIONS[] = {
    "VK_KHR_synchronization2",
    "VK_EXT_descriptor_indexing",
    "VK_KHR_maintenance4",
    "VK_EXT_robustness2",
    "VK_KHR_dynamic_rendering_local_read",
};
static const int OPTIONAL_EXTENSION_COUNT =
    (int)(sizeof(OPTIONAL_EXTENSIONS) / sizeof(OPTIONAL_EXTENSIONS[0]));

static char g_report[REPORT_SIZE];
static size_t g_report_len = 0;

static void out(const char *fmt, ...)
{
  if (g_report_len >= REPORT_SIZE - 1) {
    return;
  }
  va_list args;
  va_start(args, fmt);
  int written = vsnprintf(g_report + g_report_len, REPORT_SIZE - g_report_len, fmt, args);
  va_end(args);
  if (written > 0) {
    g_report_len += (size_t)written;
    if (g_report_len > REPORT_SIZE - 1) {
      g_report_len = REPORT_SIZE - 1;
    }
  }
}

static const char *version_string(unsigned version, char *buffer, size_t size)
{
  snprintf(buffer,
           size,
           "%u.%u.%u",
           (version >> 22) & 0x7Fu,
           (version >> 12) & 0x3FFu,
           version & 0xFFFu);
  return buffer;
}

static int has_extension(ExtensionProperties *extensions, unsigned count, const char *name)
{
  for (unsigned i = 0; i < count; i++) {
    if (strcmp(extensions[i].extensionName, name) == 0) {
      return 1;
    }
  }
  return 0;
}

/* Enumerate one driver: devices, their API and driver versions, and which extensions are present. */
static void describe_driver(const char *label,
                            PFN_enumeratePhysicalDevices enumerate_devices,
                            PFN_getPhysicalDeviceProperties get_properties,
                            PFN_enumerateDeviceExtensionProperties get_extensions,
                            PFN_destroyInstance destroy_instance,
                            void *instance)
{
  if (instance == NULL) {
    out("%s: no instance, cannot enumerate devices\n", label);
    return;
  }
  unsigned device_count = 0;
  int result = enumerate_devices(instance, &device_count, NULL);
  out("%s: vkEnumeratePhysicalDevices -> %d, %u device(s)\n", label, result, device_count);
  if (result != 0 || device_count == 0) {
    return;
  }
  if (device_count > MAX_DEVICES) {
    device_count = MAX_DEVICES;
  }
  void *devices[MAX_DEVICES] = {0};
  result = enumerate_devices(instance, &device_count, devices);
  if (result != 0) {
    out("%s: second vkEnumeratePhysicalDevices -> %d\n", label, result);
    return;
  }

  ExtensionProperties *extensions = malloc(sizeof(ExtensionProperties) * MAX_EXTENSIONS);
  if (extensions == NULL) {
    out("%s: out of memory listing extensions\n", label);
    return;
  }

  for (unsigned d = 0; d < device_count; d++) {
    /* Only the leading fields are read; the struct is much larger, so give it room. */
    unsigned char properties[4096];
    memset(properties, 0, sizeof(properties));
    get_properties(devices[d], properties);

    unsigned api_version = *(unsigned *)(properties + 0);
    unsigned driver_version = *(unsigned *)(properties + 4);
    unsigned vendor_id = *(unsigned *)(properties + 8);
    unsigned device_id = *(unsigned *)(properties + 12);
    const char *device_name = (const char *)(properties + 20);

    char api[32], driver[32];
    version_string(api_version, api, sizeof(api));
    version_string(driver_version, driver, sizeof(driver));
    out("%s: device %u '%s' vendor=0x%04x device=0x%04x api=%s driver=%s\n",
        label,
        d,
        device_name,
        vendor_id,
        device_id,
        api,
        driver);

    unsigned extension_count = 0;
    int ext_result = get_extensions(devices[d], NULL, &extension_count, NULL);
    if (ext_result != 0) {
      out("%s:   vkEnumerateDeviceExtensionProperties -> %d\n", label, ext_result);
      continue;
    }
    if (extension_count > MAX_EXTENSIONS) {
      extension_count = MAX_EXTENSIONS;
    }
    ext_result = get_extensions(devices[d], NULL, &extension_count, extensions);
    if (ext_result != 0) {
      out("%s:   second vkEnumerateDeviceExtensionProperties -> %d\n", label, ext_result);
      continue;
    }
    out("%s:   %u device extensions\n", label, extension_count);

    int missing = 0;
    for (int i = 0; i < REQUIRED_EXTENSION_COUNT; i++) {
      if (!has_extension(extensions, extension_count, REQUIRED_EXTENSIONS[i])) {
        out("%s:   MISSING %s\n", label, REQUIRED_EXTENSIONS[i]);
        missing++;
      }
    }
    out("%s:   Blender needs %d of these, %d missing\n",
        label,
        REQUIRED_EXTENSION_COUNT,
        missing);
    for (int i = 0; i < OPTIONAL_EXTENSION_COUNT; i++) {
      out("%s:   %s %s\n",
          label,
          has_extension(extensions, extension_count, OPTIONAL_EXTENSIONS[i]) ? "has" : "lacks",
          OPTIONAL_EXTENSIONS[i]);
    }
  }
  free(extensions);

  if (destroy_instance != NULL) {
    destroy_instance(instance, NULL);
  }
}

/* Create an instance with a given API version through a vkGetInstanceProcAddr. */
static void *create_instance(PFN_getInstanceProcAddr get_proc,
                             unsigned api_version,
                             PFN_createInstance *r_create,
                             PFN_destroyInstance *r_destroy,
                             int *r_result)
{
  *r_create = (PFN_createInstance)get_proc(NULL, "vkCreateInstance");
  *r_destroy = (PFN_destroyInstance)get_proc(NULL, "vkDestroyInstance");
  if (*r_create == NULL) {
    *r_result = -1;
    return NULL;
  }
  AppInfo app = {0};
  app.sType = 0; /* VK_STRUCTURE_TYPE_APPLICATION_INFO */
  app.pApplicationName = "Orbit probe";
  app.applicationVersion = 1;
  app.pEngineName = "Orbit probe";
  app.engineVersion = 1;
  app.apiVersion = api_version;

  InstanceCreateInfo create_info = {0};
  create_info.sType = 1; /* VK_STRUCTURE_TYPE_INSTANCE_CREATE_INFO */
  create_info.pApplicationInfo = &app;

  void *instance = NULL;
  *r_result = (*r_create)(&create_info, NULL, &instance);
  return instance;
}

JNIEXPORT jstring JNICALL
Java_org_orbit_probe_Probe_nativeProbe(JNIEnv *env, jclass clazz, jstring lib_dir, jstring files_dir)
{
  (void)clazz;
  const char *native_lib_dir = (*env)->GetStringUTFChars(env, lib_dir, NULL);
  const char *files = (*env)->GetStringUTFChars(env, files_dir, NULL);

  out("Orbit probe report\n");
  out("==================\n\n");

  /* Storage, because a full disk looks exactly like a broken app. */
  struct statvfs stat;
  if (statvfs(files, &stat) == 0) {
    unsigned long long free_bytes = (unsigned long long)stat.f_bavail * stat.f_frsize;
    out("Free storage where the app extracts: %llu MiB\n", free_bytes / (1024ULL * 1024ULL));
  }
  else {
    out("Free storage: could not be read\n");
  }
  out("Native library directory: %s\n\n", native_lib_dir);

  /* The system loader, exactly as Blender would reach it. */
  void *loader = dlopen("libvulkan.so.1", RTLD_NOW);
  if (loader == NULL) {
    loader = dlopen("libvulkan.so", RTLD_NOW);
  }
  out("System Vulkan loader: %s\n", loader != NULL ? "loaded" : dlerror());
  if (loader == NULL) {
    out("\nNothing more can be checked without a loader.\n");
    goto done;
  }
  {
    PFN_getInstanceProcAddr get_proc =
        (PFN_getInstanceProcAddr)dlsym(loader, "vkGetInstanceProcAddr");
    if (get_proc == NULL) {
      out("vkGetInstanceProcAddr missing from the system loader\n");
      goto done;
    }
    PFN_enumerateInstanceVersion enumerate_version =
        (PFN_enumerateInstanceVersion)get_proc(NULL, "vkEnumerateInstanceVersion");
    if (enumerate_version != NULL) {
      unsigned instance_version = 0;
      int result = enumerate_version(&instance_version);
      char text[32];
      out("vkEnumerateInstanceVersion -> %d, %s\n",
          result,
          result == 0 ? version_string(instance_version, text, sizeof(text)) : "unknown");
    }
    else {
      out("vkEnumerateInstanceVersion: not exported (Vulkan 1.0 loader)\n");
    }

    /* 1.1 is what Blender asks for; 1.3 is what Turnip would give. */
    const unsigned versions[2] = {(1u << 22) | (1u << 12), (1u << 22) | (3u << 12)};
    for (int i = 0; i < 2; i++) {
      PFN_createInstance create = NULL;
      PFN_destroyInstance destroy = NULL;
      int result = 0;
      void *instance = create_instance(get_proc, versions[i], &create, &destroy, &result);
      char text[32];
      out("\nSystem driver, instance api %s -> VkResult %d\n",
          version_string(versions[i], text, sizeof(text)),
          result);
      if (instance == NULL) {
        continue;
      }
      describe_driver("system",
                      (PFN_enumeratePhysicalDevices)get_proc(instance,
                                                             "vkEnumeratePhysicalDevices"),
                      (PFN_getPhysicalDeviceProperties)get_proc(instance,
                                                                "vkGetPhysicalDeviceProperties"),
                      (PFN_enumerateDeviceExtensionProperties)get_proc(
                          instance, "vkEnumerateDeviceExtensionProperties"),
                      destroy,
                      instance);
    }
  }

#ifdef WITH_ADRENOTOOLS
  {
    out("\nBundled Turnip driver\n--------------------\n");
    void *turnip = adrenotools_open_libvulkan(RTLD_NOW,
                                              ADRENOTOOLS_DRIVER_CUSTOM,
                                              NULL,
                                              native_lib_dir,
                                              native_lib_dir,
                                              "libvulkan_turnip.so",
                                              NULL,
                                              NULL);
    out("adrenotools_open_libvulkan -> %p\n", turnip);
    if (turnip != NULL) {
      PFN_getInstanceProcAddr get_proc =
          (PFN_getInstanceProcAddr)dlsym(turnip, "vkGetInstanceProcAddr");
      out("vkGetInstanceProcAddr from Turnip -> %p\n", (void *)get_proc);
      if (get_proc != NULL) {
        const unsigned versions[2] = {(1u << 22) | (1u << 12), (1u << 22) | (3u << 12)};
        for (int i = 0; i < 2; i++) {
          PFN_createInstance create = NULL;
          PFN_destroyInstance destroy = NULL;
          int result = 0;
          void *instance = create_instance(get_proc, versions[i], &create, &destroy, &result);
          char text[32];
          out("\nTurnip, instance api %s -> VkResult %d\n",
              version_string(versions[i], text, sizeof(text)),
              result);
          if (instance == NULL) {
            continue;
          }
          describe_driver("turnip",
                          (PFN_enumeratePhysicalDevices)get_proc(instance,
                                                                 "vkEnumeratePhysicalDevices"),
                          (PFN_getPhysicalDeviceProperties)get_proc(
                              instance, "vkGetPhysicalDeviceProperties"),
                          (PFN_enumerateDeviceExtensionProperties)get_proc(
                              instance, "vkEnumerateDeviceExtensionProperties"),
                          destroy,
                          instance);
        }
      }
    }
  }
#else
  out("\nBuilt without the bundled driver, so Turnip was not checked.\n");
#endif

done:
  out("\nEnd of report.\n");
  jstring result = (*env)->NewStringUTF(env, g_report);
  (*env)->ReleaseStringUTFChars(env, lib_dir, native_lib_dir);
  (*env)->ReleaseStringUTFChars(env, files_dir, files);
  return result;
}
