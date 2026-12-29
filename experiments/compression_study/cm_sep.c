/* Minimal bitwise context-mixing model with a pluggable decision tree.
 *
 * Each byte is coded as the sequence of binary decisions on its root-to-leaf path in
 * the tree (from trees.py). Every context model predicts each decision; a gated
 * logistic mixer (weights selected by tree node) combines them. We report the ideal
 * code length, sum(-log2 p(actual decision)), which an arithmetic coder matches to
 * within a few bytes. The model is identical for every tree; only the tree changes.
 *
 * usage: cm_sep tree_file data_file [max_bytes|0] [word_boundary_byte]
 */
#include <stdio.h>
#include <stdlib.h>
#include <stdint.h>
#include <string.h>
#include <math.h>
#include <ctype.h>

#define NM 8              /* number of context models */
#define TBITS 23          /* slots per model = 2^TBITS */
#define TSIZE (1u << TBITS)
#define LIMIT 60          /* adaptation count cap */

typedef struct { uint16_t p; uint16_t n; } Slot;

static int plen[256], pnode[256][32], pbit[256][32];
static Slot *T[NM];
static float W[256][NM + 1];

static inline float stretch(float p) { return logf(p / (1.0f - p)); }
static inline float squash(float x) { if (x > 30) x = 30; if (x < -30) x = -30; return 1.0f / (1.0f + expf(-x)); }
static inline uint32_t hash32(uint64_t x) { x ^= x >> 33; x *= 0xff51afd7ed558ccdULL; x ^= x >> 33; x *= 0xc4ceb9fe1a85ec53ULL; x ^= x >> 33; return (uint32_t)x; }

int main(int argc, char **argv) {
    if (argc < 3) { fprintf(stderr, "usage: cm tree data [max]\n"); return 1; }
    FILE *tf = fopen(argv[1], "r");
    for (int i = 0; i < 256; i++) {
        int b, L; if (fscanf(tf, "%d %d", &b, &L) != 2) return 2;
        plen[b] = L;
        for (int k = 0; k < L; k++) if (fscanf(tf, "%d %d", &pnode[b][k], &pbit[b][k]) != 2) return 3;
    }
    fclose(tf);
    FILE *df = fopen(argv[2], "rb");
    fseek(df, 0, SEEK_END); long n = ftell(df); fseek(df, 0, SEEK_SET);
    if (argc > 3 && atol(argv[3]) > 0 && atol(argv[3]) < n) n = atol(argv[3]);
    int SEP = argc > 4 ? atoi(argv[4]) : 32;   /* word-boundary byte of this encoding */
    uint8_t *buf = malloc(n); if (fread(buf, 1, n, df) != (size_t)n) return 4; fclose(df);

    for (int m = 0; m < NM; m++) { T[m] = malloc(sizeof(Slot) * TSIZE); for (uint32_t i = 0; i < TSIZE; i++) { T[m][i].p = 32768; T[m][i].n = 0; } }
    for (int i = 0; i < 256; i++) for (int m = 0; m <= NM; m++) W[i][m] = 0.3f;

    double total = 0, chunk = 0; long chunk_start = 0; const long CH = 1000000;
    uint64_t h1 = 0, word = 0, prevword = 0; /* rolling state */
    uint32_t ctx[NM];
    float st[NM + 1];
    uint32_t idx[NM];

    for (long i = 0; i < n; i++) {
        /* contexts from history: orders 0,1,2,3,4,6, current word, prev word + current word */
        uint64_t c1 = i >= 1 ? buf[i-1] : 0, c2 = i >= 2 ? buf[i-2] : 0, c3 = i >= 3 ? buf[i-3] : 0;
        uint64_t c4 = i >= 4 ? buf[i-4] : 0, c5 = i >= 5 ? buf[i-5] : 0, c6 = i >= 6 ? buf[i-6] : 0;
        ctx[0] = 0;
        ctx[1] = hash32(1ULL << 56 | c1);
        ctx[2] = hash32(2ULL << 56 | c1 << 8 | c2);
        ctx[3] = hash32(3ULL << 56 | c1 << 16 | c2 << 8 | c3);
        ctx[4] = hash32(4ULL << 56 | c1 << 24 | c2 << 16 | c3 << 8 | c4);
        ctx[5] = hash32(5ULL << 56 | c1 << 40 | c2 << 32 | c3 << 24 | c4 << 16 | c5 << 8 | c6);
        ctx[6] = hash32(word * 0x9E3779B97F4A7C15ULL + 6);
        ctx[7] = hash32((prevword * 0x2545F4914F6CDD1DULL) ^ (word * 0x9E3779B97F4A7C15ULL) ^ 7);

        int b = buf[i];
        double bytecost = 0;
        for (int k = 0; k < plen[b]; k++) {
            int node = pnode[b][k], bit = pbit[b][k];
            float dot = 0;
            for (int m = 0; m < NM; m++) {
                idx[m] = (ctx[m] + (uint32_t)node * 0x9E3779B1u) & (TSIZE - 1);
                float p = (T[m][idx[m]].p + 0.5f) / 65536.0f;
                st[m] = stretch(p);
                dot += W[node][m] * st[m];
            }
            st[NM] = 1.0f; dot += W[node][NM] * 0.3f;
            float p = squash(dot);
            if (p < 1.0f/4096) p = 1.0f/4096; if (p > 1 - 1.0f/4096) p = 1 - 1.0f/4096;
            bytecost += -log2(bit ? p : 1 - p);
            /* update mixer */
            float err = (float)bit - p;
            const float lr = 0.02f;
            for (int m = 0; m < NM; m++) W[node][m] += lr * err * st[m];
            W[node][NM] += lr * err * 0.3f;
            /* update context models */
            for (int m = 0; m < NM; m++) {
                Slot *s = &T[m][idx[m]];
                int target = bit ? 65535 : 0;
                s->p += (target - (int)s->p) / (s->n + 1.5f);
                if (s->n < LIMIT) s->n++;
            }
        }
        total += bytecost; chunk += bytecost;
        /* update word state */
        /* word = units since the last word boundary (same definition for every encoding) */
        if (b != SEP) word = (word + b + 1) * 0x100000001B3ULL;
        else { prevword = word; word = 0; }
        if (i + 1 == n) {
            printf("chunk %ld %.4f\n", chunk_start / CH, chunk / (i + 1 - chunk_start));
            fflush(stdout);
            chunk = 0; chunk_start = i + 1;
        }
    }
    printf("TOTAL bytes=%ld bits=%.0f bpc=%.5f compressed_bytes=%.0f\n", n, total, total / n, total / 8);
    return 0;
}
