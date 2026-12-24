/* Linux x86-64 companion to sample_cpu.py. Stream the child pid followed by
 * complete perf records. Only the target inherits the caller's stdin/stdout. */
#define _GNU_SOURCE
#include <errno.h>
#include <fcntl.h>
#include <limits.h>
#include <linux/perf_event.h>
#include <poll.h>
#include <sched.h>
#include <signal.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <sys/mman.h>
#include <sys/resource.h>
#include <sys/syscall.h>
#include <sys/wait.h>
#include <time.h>
#include <unistd.h>

static struct perf_event_attr attr = {
    .type = PERF_TYPE_SOFTWARE,
    .size = sizeof(struct perf_event_attr),
    .config = PERF_COUNT_SW_CPU_CLOCK,
    .freq = 1,
    .sample_freq = 997,
    .sample_type = PERF_SAMPLE_IP | PERF_SAMPLE_TID | PERF_SAMPLE_TIME,
    .disabled = 1,
    .enable_on_exec = 1,
    .inherit = 1,
    .exclude_kernel = 1,
    .exclude_hv = 1,
    .mmap = 1,
    .mmap2 = 1,
    .task = 1,
    .sample_id_all = 1,
    .use_clockid = 1,
    .clockid = CLOCK_MONOTONIC,
    .wakeup_events = 64,
};

static pid_t child;

static void fail(const char *what) {
    perror(what);
    if (child > 0) {
        kill(child, SIGKILL);
        while (waitpid(child, NULL, 0) < 0 && errno == EINTR) {}
    }
    exit(125);
}

static void drain(FILE *output, struct perf_event_mmap_page *ring) {
    uint64_t head = __atomic_load_n(&ring->data_head, __ATOMIC_ACQUIRE);
    uint64_t tail = ring->data_tail;
    uint64_t size = ring->data_size;
    if (!size || head - tail > size) {
        errno = EOVERFLOW;
        fail("perf ring");
    }
    const char *data = (const char *)ring + ring->data_offset;
    while (tail != head) {
        uint64_t start = tail % size;
        uint64_t n = head - tail < size - start ? head - tail : size - start;
        if (fwrite(data + start, 1, n, output) != n)
            fail("write perf records");
        tail += n;
    }
    __atomic_store_n(&ring->data_tail, head, __ATOMIC_RELEASE);
}

int main(int argc, char **argv) {
    if (argc < 3)
        return 125;
    char *end;
    long fd = strtol(argv[1], &end, 10);
    if (*end || fd < 3 || fd > INT_MAX)
        return 125;
    FILE *output = fdopen((int)fd, "wb");
    if (!output)
        fail("open perf stream");
    int gate[2];
    if (pipe2(gate, O_CLOEXEC) < 0)
        fail("pipe2");
    child = fork();
    if (child < 0)
        fail("fork");
    if (!child) {
        close((int)fd);
        close(gate[1]);
        char ready;
        if (read(gate[0], &ready, 1) != 1)
            _exit(125);
        execv(argv[2], argv + 2);
        perror("execv");
        _exit(126);
    }
    close(gate[0]);
    /* A task event with inherit and cpu=-1 cannot own a ring. Give each
     * allowed CPU its own output ring, retaining the child pid filter. */
    cpu_set_t allowed;
    if (sched_getaffinity(child, sizeof(allowed), &allowed) < 0)
        fail("sched_getaffinity");
    struct pollfd fds[CPU_SETSIZE];
    struct perf_event_mmap_page *rings[CPU_SETSIZE];
    int count = 0;
    size_t bytes = 5 * (size_t)sysconf(_SC_PAGESIZE);
    for (int cpu = 0; cpu < CPU_SETSIZE; ++cpu) {
        if (!CPU_ISSET(cpu, &allowed))
            continue;
        int event = syscall(SYS_perf_event_open, &attr, child, cpu, -1, PERF_FLAG_FD_CLOEXEC);
        if (event < 0)
            fail("perf_event_open");
        fds[count] = (struct pollfd){.fd = event, .events = POLLIN};
        rings[count] = mmap(NULL, bytes, PROT_READ | PROT_WRITE, MAP_SHARED, event, 0);
        if (rings[count] == MAP_FAILED)
            fail("mmap perf ring for each CPU (check taskset and locked memory limit)");
        ++count;
    }
    if (fwrite(&child, sizeof(child), 1, output) != 1 || write(gate[1], "x", 1) != 1)
        fail("start collection");
    close(gate[1]);
    int status;
    struct rusage usage;
    while (child > 0) {
        if (poll(fds, count, 20) < 0 && errno != EINTR)
            fail("poll");
        pid_t result = wait4(child, &status, WNOHANG, &usage);
        if (result < 0 && errno != EINTR)
            fail("wait4");
        if (result > 0)
            child = 0;
        for (int i = 0; i < count; ++i)
            drain(output, rings[i]);
    }
    if (fclose(output))
        fail("close perf stream");
    fprintf(stderr, "dock-rusage-us %lld %lld\n",
            1000000LL * usage.ru_utime.tv_sec + usage.ru_utime.tv_usec,
            1000000LL * usage.ru_stime.tv_sec + usage.ru_stime.tv_usec);
    return WIFEXITED(status) ? WEXITSTATUS(status) : 128 + WTERMSIG(status);
}
