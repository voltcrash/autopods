/* LD_PRELOAD shim for the comparison: Bluetooth L2CAP sockets become Unix ones, so the helper can
 * open its AAP channel to the fake AirPods in world.py. The socket's name carries the address and
 * PSM, so asking for the wrong ones fails. */
#define _GNU_SOURCE
#include <dlfcn.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/socket.h>
#include <sys/un.h>

#define AF_BT 31

int socket(int domain, int type, int protocol)
{
	int (*real)(int, int, int) = dlsym(RTLD_NEXT, "socket");
	return domain == AF_BT ? real(AF_UNIX, type, 0) : real(domain, type, protocol);
}

int connect(int fd, const struct sockaddr *addr, socklen_t len)
{
	int (*real)(int, const struct sockaddr *, socklen_t) = dlsym(RTLD_NEXT, "connect");
	if (addr->sa_family != AF_BT)
		return real(fd, addr, len);
	const unsigned char *a = (const unsigned char *)addr;
	struct sockaddr_un un = { .sun_family = AF_UNIX };
	snprintf(un.sun_path, sizeof un.sun_path, "%s/pods-%02x%02x%02x%02x%02x%02x-%04x", getenv("FAKE_PODS"),
		 a[9], a[8], a[7], a[6], a[5], a[4], a[2] | a[3] << 8);
	return real(fd, (struct sockaddr *)&un, sizeof un);
}
