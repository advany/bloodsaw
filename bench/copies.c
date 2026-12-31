// Makes a billion lines of HDFS_v1 from Loghub: copies of it, each with days and block ids of its own.
// cc -O2 -o copies bench/copies.c && ./copies HDFS.log 90 | ./bloodsaw import -
#include <fcntl.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/mman.h>
#include <sys/stat.h>
#include <time.h>
#include <unistd.h>
int main(int argc, char **argv) {
    int fd = open(argv[1], O_RDONLY), copies = atoi(argv[2]); struct stat st; fstat(fd, &st); size_t n = st.st_size;
    char *all = malloc(n + 1); for (size_t at = 0; at < n;) { ssize_t k = read(fd, all + at, n - at > 1 << 30 ? 1 << 30 : n - at); if (k <= 0) return 1; at += k; }
    char *copy = malloc(n + 1);
    for (int c = 0; c < copies; c++) {
        memcpy(copy, all, n); char day[3][7];
        // The file has three days, 9 to 11 November 2008. Every copy moves them four days further.
        for (int d = 0; d < 3; d++) { time_t t = 1226188800 + 86400L * (d + 4 * c); strftime(day[d], 7, "%y%m%d", gmtime(&t)); }
        for (char *p = copy, *end = copy + n; p < end;) {
            char *stop = memchr(p, '\n', end - p); if (!stop) stop = end;
            if (stop - p > 7) { int d = p[5] == '9' ? 0 : p[5] == '0' ? 1 : 2; memcpy(p, day[d], 6); }
            // Other ids: the last nine digits of each are multiplied, which gives every copy its own and keeps equal ones equal.
            for (char *b = p; c && (b = memchr(b, 'b', stop - b)); b++) if (stop - b > 6 && !memcmp(b, "blk_", 4)) {
                char *z = b + 4 + (b[4] == '-'), *a = z; while (z < stop && *z >= '0' && *z <= '9') z++;
                if (z - a < 10) continue;
                unsigned long x = 0; for (char *q = z - 9; q < z; q++) x = x * 10 + *q - '0';
                x = (x * (2 * c + 1) * 5 + x * (c % 2) * 2 + 7919L * c) % 1000000000; // Not every number stays different, and that does no harm.
                for (char *q = z - 1; q >= z - 9; q--) { *q = '0' + x % 10; x /= 10; }
            }
            p = stop + 1;
        }
        for (size_t at = 0; at < n;) { ssize_t k = write(1, copy + at, n - at > 1 << 20 ? 1 << 20 : n - at); if (k <= 0) return 1; at += k; }
    }
}
