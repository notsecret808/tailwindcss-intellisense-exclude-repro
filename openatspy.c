/* LD_PRELOAD interposer: logs every absolute-path open to $OPENSPY_LOG
 * (default /tmp/twbug/opens.log). Recursion-safe: logging uses raw syscall().
 * Logs successful opens and EMFILE failures (fd<0, errno==EMFILE).
 * Build: gcc -shared -fPIC -O2 -o openatspy.so openatspy.c
 */
#define _GNU_SOURCE
#include <dlfcn.h>
#include <errno.h>
#include <fcntl.h>
#include <stdio.h>
#include <stdarg.h>
#include <stdlib.h>
#include <string.h>
#include <sys/syscall.h>
#include <unistd.h>

static void log_line(const char *kind, int fd, const char *path) {
    const char *logpath = getenv("OPENSPY_LOG");
    if (!logpath) logpath = "/tmp/twbug/opens.log";
    long logfd = syscall(SYS_openat, AT_FDCWD, logpath, O_WRONLY | O_APPEND | O_CREAT, 0644);
    if (logfd < 0) return;
    char buf[4096];
    int n = snprintf(buf, sizeof buf, "%d %s %d %s\n", (int)getpid(), kind, fd, path);
    if (n > 0) syscall(SYS_write, logfd, buf, n);
    syscall(SYS_close, logfd);
}

static void maybe_log(int fd, const char *path) {
    if (!path || path[0] != '/') return;
    if (fd >= 0) {
        if (strstr(path, "/proc/") == path) return;
        log_line("ok", fd, path);
    } else if (errno == EMFILE) {
        log_line("EMFILE", fd, path);
    }
}

int openat(int dirfd, const char *pathname, int flags, ...) {
    static int (*real)(int, const char *, int, ...);
    if (!real) real = dlsym(RTLD_NEXT, "openat");

    mode_t mode = 0;
    if (flags & (O_CREAT | O_TMPFILE)) {
        va_list ap;
        va_start(ap, flags);
        mode = va_arg(ap, mode_t);
        va_end(ap);
    }
    errno = 0;
    int fd = real(dirfd, pathname, flags, mode);
    maybe_log(fd, pathname);
    return fd;
}

int open64(const char *pathname, int flags, ...) {
    static int (*real)(const char *, int, ...);
    if (!real) real = dlsym(RTLD_NEXT, "open64");

    mode_t mode = 0;
    if (flags & (O_CREAT | O_TMPFILE)) {
        va_list ap;
        va_start(ap, flags);
        mode = va_arg(ap, mode_t);
        va_end(ap);
    }
    errno = 0;
    int fd = real(pathname, flags, mode);
    maybe_log(fd, pathname);
    return fd;
}

int open(const char *pathname, int flags, ...) {
    static int (*real)(const char *, int, ...);
    if (!real) real = dlsym(RTLD_NEXT, "open");

    mode_t mode = 0;
    if (flags & (O_CREAT | O_TMPFILE)) {
        va_list ap;
        va_start(ap, flags);
        mode = va_arg(ap, mode_t);
        va_end(ap);
    }
    errno = 0;
    int fd = real(pathname, flags, mode);
    maybe_log(fd, pathname);
    return fd;
}
