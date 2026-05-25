/* LD_PRELOAD shim: zero-initialize every heap allocation.
 *
 * WebWork's timeline code passes an uninitialized length to QString::append,
 * which works by luck on Ubuntu's allocator but reads as garbage on Arch and
 * triggers std::bad_alloc. If that length lives in heap memory, forcing all
 * allocations to zero makes it read as 0 (append nothing) instead of garbage.
 */
#define _GNU_SOURCE
#include <dlfcn.h>
#include <string.h>
#include <stddef.h>

static void *(*real_malloc)(size_t);
static void *(*real_calloc)(size_t, size_t);
static void *(*real_realloc)(void *, size_t);

/* Tiny arena to satisfy any allocations dlsym() makes while we resolve it. */
static char boot[16384];
static size_t boot_off;
static int in_init;

static void init_real(void) {
    in_init = 1;
    real_malloc  = dlsym(RTLD_NEXT, "malloc");
    real_calloc  = dlsym(RTLD_NEXT, "calloc");
    real_realloc = dlsym(RTLD_NEXT, "realloc");
    in_init = 0;
}

static void *boot_alloc(size_t n) {
    void *p = &boot[boot_off];
    boot_off += (n + 15u) & ~((size_t)15u);
    if (boot_off > sizeof(boot)) return NULL;
    return p;
}

void *malloc(size_t size) {
    if (in_init) return boot_alloc(size);
    if (!real_malloc) init_real();
    void *p = real_malloc(size);
    if (p) memset(p, 0, size);
    return p;
}

void *calloc(size_t n, size_t s) {
    if (in_init) return boot_alloc(n * s);
    if (!real_calloc) init_real();
    return real_calloc(n, s); /* already zeroed by the C library */
}

void *realloc(void *ptr, size_t size) {
    if (!real_realloc) init_real();
    return real_realloc(ptr, size); /* preserves existing contents */
}
