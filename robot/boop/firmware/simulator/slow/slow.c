// slow.c - the slow memory of Boop's chip, as a plugin for the simulator (QEMU).
//
// The simulator runs every instruction, but for it all memory is equally fast. The real chip has little fast memory inside. The code (flash) and nearly everything
// that LVGL and our screens keep (PSRAM) lie outside, and come through two caches of 32 kB: one for code with lines of 32 bytes, one for data with lines of 64, both
// with 8 places for each line. Both halves of the chip share them. A line that is not there costs as much time as 250 to 450 instructions. This file sees every
// instruction and every look at the memory. It counts which lines would be missing, and how many clocks the instructions themselves take.
//
// The program says with a write to "slow_note" what it is doing (main.cpp): then the numbers belong to a picture and to a screen.
//
//   -plugin slow.so,names=<nm of the program>,out=<folder>[,others=<n>]
//   others: after so many instructions of the drawing everything in the caches is gone, because somebody else has used them: the listener for "Hi, Stack Chan",
//           the microphone, the Wi-Fi. 0: never
//
// It writes frames.csv (one line for each picture), functions.csv (which function waits how often, by itself and with all that it calls) and lines.csv (which lines
// of the memory are missing most often). slow.py makes time out of them.
#include <inttypes.h>
#include <qemu-plugin.h>
#include <stdbool.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

QEMU_PLUGIN_EXPORT int qemu_plugin_version = QEMU_PLUGIN_VERSION;

enum { CLASSES = 17, MADE = 15, BIG, HALF = 320 * 240 / 2, STACK = 256, DRAWS = 1 };       // BIG: every picture that paints half of the glass or more, once again. MADE: every one that only makes a screen (Boop::hide), it paints a single point. DRAWS: the half of the chip on which the pictures are made
typedef struct { uint64_t work, clocks, data, back, code; } Cost;               // instructions and their clocks; lines of data that were missing, and that had to be written back before; lines of code
static void add(Cost* to, const Cost* c) { to->work += c->work, to->clocks += c->clocks, to->data += c->data, to->back += c->back, to->code += c->code; }
static Cost less(Cost a, Cost b) { return (Cost){a.work - b.work, a.clocks - b.clocks, a.data - b.data, a.back - b.back, a.code - b.code}; }
static void write_cost(FILE* f, const Cost* c) { fprintf(f, ",%" PRIu64 ",%" PRIu64 ",%" PRIu64 ",%" PRIu64 ",%" PRIu64, c->work, c->clocks, c->data, c->back, c->code); }

// ---------------------------------------------------------------- the functions of the program
typedef struct { uint32_t at, size; char* name; int deep, touched; Cost now, all, own[CLASSES], with[CLASSES]; } Function;   // now, all: in this picture, by itself and with what it calls
static Function* fn;
static int fns;
static uint32_t note_at;

static int function_at(uint32_t at)
{
    int a = 0, b = fns;
    while (b - a > 1) { const int m = (a + b) / 2; if (fn[m].at <= at) a = m; else b = m; }
    return a;
}

static void read_names(const char* file)                                        // "42001234 00000056 T name", sorted by the address
{
    FILE* f = fopen(file, "r");
    char line[2000];
    int room = 0;
    if (!f) { fprintf(stderr, "slow: no %s\n", file); exit(3); }
    fns = 1, fn = calloc(room = 1 << 15, sizeof *fn), fn[0].name = strdup("somewhere in the chip's own ROM");
    while (fgets(line, sizeof line, f)) {
        unsigned at, size = 0;
        char kind, name[1800];
        if (sscanf(line, "%x %x %c %1799[^\n]", &at, &size, &kind, name) != 4 && (size = 0, sscanf(line, "%x %c %1799[^\n]", &at, &kind, name) != 3)) continue;
        if (!strcmp(name, "slow_note")) note_at = at;
        if (!strchr("tTwWvV", kind) && !(strchr("aA", kind) && at >> 20 == 0x400)) continue;                  // A: functions that Espressif has put into the chip itself, such as memcpy
        if (fn[fns - 1].at == at) continue;
        if (fns == room) fn = realloc(fn, sizeof *fn * (room *= 2)), memset(fn + fns, 0, sizeof *fn * (room - fns));
        fn[fns].at = at, fn[fns].size = size, fn[fns++].name = strdup(name);
    }
    fclose(f);
    if (!note_at) { fprintf(stderr, "slow: the program has no slow_note\n"); exit(3); }
}

// ---------------------------------------------------------------- a cache: 32 kB, 8 places for each line, the one that was not used for the longest time goes
typedef struct { uint32_t line; bool dirty; } Place;
typedef struct { int shift, sets; Place place[128][8]; } Cache;
static Cache code = {5, 128}, data = {6, 64};

static bool here(Cache* c, uint32_t at, bool writes, bool* back)                // is it there? Afterwards it is, at the front
{
    const uint32_t line = (at >> c->shift) + 1;                                 // + 1: 0 is an empty place
    Place* p = c->place[(at >> c->shift) & (c->sets - 1)];
    int i = 0;
    while (i < 8 && p[i].line != line) i++;
    const bool there = i < 8;
    if (!there) i = 7, *back = p[7].line && p[7].dirty;
    const Place first = {line, writes || (there && p[i].dirty)};
    for (; i > 0; i--) p[i] = p[i - 1];
    p[0] = first;
    return there;
}

// ---------------------------------------------------------------- which lines are missing most often
typedef struct { uint32_t line, n; } Missing;
static Missing* missing;
enum { MISSING = 1 << 20 };
static void note_missing(uint32_t line)
{
    uint32_t i = line * 2654435761u >> 12;
    while (missing[i].line && missing[i].line != line) i = (i + 1) % MISSING;
    missing[i].line = line, missing[i].n++;
}

// ---------------------------------------------------------------- the clocks of an instruction
// Each one takes one clock, if the numbers it needs are ready. One from the memory is ready a clock later, one that the part for fractions (FPU) works out three
// clocks later: Espressif's own table for esp-dsp gives 17 clocks for the nine steps of dsps_biquad_f32_ae32, and 4 for the three of dsps_dotprod_f32_ae32, and
// so does this. A jump costs two more. Registers: 0 to 15 for whole numbers, 16 to 31 for fractions, 32 to 47 for yes or no
enum { REGS = 48 };
typedef struct { int in[4], n, out, ready; bool turns; } Step;

static Step decode(const uint8_t* c, size_t size)
{
    Step a = {.out = -1, .ready = 1};
    const int op0 = c[0] & 15, t = c[0] >> 4, s = c[1] & 15, r = c[1] >> 4, op1 = size > 2 ? c[2] & 15 : 0, op2 = size > 2 ? c[2] >> 4 : 0;
#define NEEDS(x) (a.in[a.n++] = (x))
#define GIVES(x, when) (a.out = (x), a.ready = (when))
    switch (op0) {
        case 0:
            if (op1 == 0 && op2 == 0) a.turns = (r == 0 && t >= 8), NEEDS(s);                                       // ret, jx, callx
            else if (op1 <= 5 || op1 == 9) NEEDS(s), NEEDS(t), GIVES(r, (op1 == 1 && op2 >= 12) || (op1 == 2 && op2 >= 8 && op2 < 12) ? 2 : op1 == 2 && op2 >= 12 ? 12 : 1);        // multiply, divide
            else if (op1 == 8) { NEEDS(s), NEEDS(t); if (op2 < 4) GIVES(16 + r, 2); else NEEDS(16 + r); }           // lsx, ssx
            else if (op1 == 10 && op2 < 8) { NEEDS(16 + s), NEEDS(16 + t); if (op2 >= 4) NEEDS(16 + r); GIVES(16 + r, 4); }         // add, sub, mul, madd, msub
            else if (op1 == 10 && (op2 < 12 || op2 == 14)) NEEDS(16 + s), GIVES(r, 4);                              // round, trunc, floor, ceil
            else if (op1 == 10 && op2 < 14) NEEDS(s), GIVES(16 + r, 4);                                             // float
            else if (op1 == 10) { if (t == 5) NEEDS(s), GIVES(16 + r, 2); else NEEDS(16 + s), GIVES(t == 4 ? r : 16 + r, 2); }     // wfr, rfr, mov, abs, neg
            else if (op1 == 11 && op2 < 8) NEEDS(16 + s), NEEDS(16 + t), GIVES(32 + r, 3);                          // is it less?
            else if (op1 == 11) NEEDS(16 + s), NEEDS(16 + r), NEEDS(op2 < 12 ? t : 32 + t), GIVES(16 + r, 2);       // take it if
            break;
        case 1: GIVES(t, 2); break;                                             // l32r
        case 2: { NEEDS(s); if (r == 4 || r == 5 || r == 6) NEEDS(t); else GIVES(t, r < 10 ? 2 : 1); break; }
        case 3: { NEEDS(s); if (r & 4) NEEDS(16 + t); else GIVES(16 + t, 2); break; }                               // lsi, ssi
        case 5: a.turns = true; break;                                          // call
        case 6: {
            const int n = t & 3, m = t >> 2;
            a.turns = n != 3 || m > 1 || (m == 1 && r < 2);
            if (n) NEEDS(n == 3 && m == 1 && r < 2 ? 32 + s : s);
            break;
        }
        case 7: a.turns = true, NEEDS(s), NEEDS(t); break;
        case 8: NEEDS(s), GIVES(t, 2); break;                                   // l32i.n
        case 9: NEEDS(s), NEEDS(t); break;
        case 10: NEEDS(s), NEEDS(t), GIVES(r, 1); break;
        case 11: NEEDS(s), GIVES(r, 1); break;
        case 12: { if (t & 8) a.turns = true, NEEDS(s); else GIVES(s, 1); break; }                                  // beqz.n, movi.n
        case 13: { if (r == 0) NEEDS(s), GIVES(t, 1); else a.turns = r == 15 && t < 2; break; }                     // mov.n, ret.n
        default: break;
    }
#undef NEEDS
#undef GIVES
    return a;
}

// ---------------------------------------------------------------- the running program
static Cost sum;                                                                // of the half that draws
static uint64_t others, until;
static int stack[STACK], depth, touched[1 << 16], touches;                      // who called whom. An interrupt or another task may leave it a little wrong for a moment, so it is only made to fit, never trusted
static Cost begin[STACK];
static int ended;                                                               // how the last piece of code ended: 1 with a call, 2 with a return
static bool counts;                                                             // between two pictures nothing is counted

static Function* touch(int f)
{
    if (!fn[f].touched && touches < 1 << 16) fn[f].touched = 1, touched[touches++] = f;
    return &fn[f];
}
static void enter(int f)
{
    if (depth == STACK) return;
    stack[depth] = f, begin[depth++] = sum, touch(f)->deep++;
}
static void leave(void)
{
    Function* f = touch(stack[--depth]);
    if (--f->deep == 0) { const Cost c = less(sum, begin[depth]); add(&f->all, &c); }           // a function that calls itself counts once
}

typedef struct {                                                                // a piece of code without a jump inside
    uint32_t at, end, line[60];
    int lines, n, f, ends, clocks;
    bool turns, late;                                                           // its last step is a jump; some of its numbers are not ready when it is over
    uint8_t need[REGS], ready[REGS];                                            // when the piece first needs a register, and how many clocks after its end one of them is ready
} Piece;
static const Piece* was;                                                        // the piece before

static void runs(unsigned cpu, void* p)
{
    const Piece* b = p;
    if (cpu == DRAWS && counts) {
        if (ended == 1) enter(b->f);
        else if (ended == 2) {
            int i = depth - 1;
            while (i >= 0 && stack[i] != b->f) i--;
            if (i < 0 && depth < 3) { while (depth) leave(); enter(b->f); }     // back in a function that was there before the counting began
            else if (i >= 0) while (depth - 1 > i) leave();
        }
        const bool jumped = was && was->turns && was->end != b->at;
        int wait = jumped ? 2 : 0;
        if (was && was->late) for (int i = jumped ? 16 : 0; i < REGS; i++) if (was->ready[i] - b->need[i] > wait) wait = was->ready[i] - b->need[i];
        const int clocks = b->clocks + wait;
        was = b, ended = b->ends, sum.work += b->n, sum.clocks += clocks;
        Cost* c = &touch(b->f)->now;
        c->work += b->n, c->clocks += clocks;
        if (others && sum.work >= until) until = sum.work + others, memset(code.place, 0, sizeof code.place), memset(data.place, 0, sizeof data.place);
    }
    bool back = false;
    for (int i = 0; i < b->lines; i++) if (!here(&code, b->line[i], false, &back) && cpu == DRAWS && counts) sum.code++, fn[b->f].now.code++;
}

static FILE* frames;
static uint64_t strips, points;
static Cost picture, painting;

static void told(uint32_t v, int f)                                                  // 1: work for the next picture begins. 2: now it is painted. 3: a strip with v points went out. 4: done, it belongs to screen v
{
    const uint32_t what = v >> 24;
    v &= 0xFFFFFF;
    if (what == 1 && !counts) picture = sum, strips = points = 0, counts = true, ended = 0, was = NULL, enter(f);
    if (what == 2) painting = sum;
    if (what == 3) strips++, points += v;
    if (what != 4) return;
    while (depth) leave();
    counts = false;
    const Cost think = less(painting, picture), draw = less(sum, painting);
    fprintf(frames, "%u,%" PRIu64 ",%" PRIu64, v, strips, points), write_cost(frames, &think), write_cost(frames, &draw), fputc('\n', frames);
    for (int i = 0; i < touches; i++) {
        Function* f = &fn[touched[i]];
        const uint32_t also = points >= HALF ? BIG : points == 1 ? MADE : v;
        if (v < MADE) add(&f->own[v], &f->now), add(&f->with[v], &f->all);
        if (also != v) add(&f->own[also], &f->now), add(&f->with[also], &f->all);
        f->now = f->all = (Cost){0}, f->touched = f->deep = 0;
    }
    touches = 0;
}

static void looks(unsigned cpu, qemu_plugin_meminfo_t info, uint64_t where, void* p)
{
    const uint32_t at = where;
    const bool writes = qemu_plugin_mem_is_store(info);
    if (at == note_at && writes) { told(qemu_plugin_mem_get_value(info).data.u32, (int)(intptr_t)p); return; }
    const uint32_t part = at >> 25;
    if (part != 0x3C >> 1 && part != 0x42 >> 1) return;                         // inside the chip: always there
    bool back = false;
    const bool numbers = part == 0x42 >> 1;                                     // numbers that stand between the code come through the cache for code
    if (here(numbers ? &code : &data, at, writes, &back) || cpu != DRAWS || !counts) return;
    Function* f = touch((int)(intptr_t)p);
    if (numbers) { sum.code++, f->now.code++; return; }
    sum.data++, f->now.data++, note_missing(at >> 6);
    if (back) sum.back++, f->now.back++;
}

static void translated(qemu_plugin_id_t id, struct qemu_plugin_tb* tb)
{
    const size_t n = qemu_plugin_tb_n_insns(tb);
    Piece* b = calloc(1, sizeof *b);
    b->n = (int)n, b->at = (uint32_t)qemu_plugin_tb_vaddr(tb), b->f = function_at(b->at);
    int ready[REGS] = {0};
    memset(b->need, 255, sizeof b->need);
    for (size_t i = 0; i < n; i++) {
        struct qemu_plugin_insn* in = qemu_plugin_tb_get_insn(tb, i);
        const uint32_t at = (uint32_t)qemu_plugin_insn_vaddr(in), end = at + (uint32_t)qemu_plugin_insn_size(in) - 1;
        if (at >> 25 == 0x42 >> 1) for (uint32_t l = at >> 5; l <= end >> 5; l++) if (b->lines < 60 && (!b->lines || b->line[b->lines - 1] >> 5 != l)) b->line[b->lines++] = l << 5;
        uint8_t c[3] = {0};
        qemu_plugin_insn_data(in, c, sizeof c);
        const Step a = decode(c, qemu_plugin_insn_size(in));
        int now = b->clocks;
        for (int k = 0; k < a.n; k++) if (ready[a.in[k]] > now) now = ready[a.in[k]];
        for (int k = 0; k < a.n; k++) if (b->need[a.in[k]] == 255 && !ready[a.in[k]]) b->need[a.in[k]] = now < 200 ? now : 200;
        if (a.out >= 0) ready[a.out] = now + a.ready;
        b->clocks = now + 1, b->end = end + 1, b->turns = a.turns;
        // a look at the stack (l32i.n, s32i.n, l32i, s32i with a1) stays inside the chip: not to ask makes the simulator a third quicker
        const bool narrow = (c[0] & 15) == 8 || (c[0] & 15) == 9, wide = (c[0] & 15) == 2 && ((c[1] >> 4) == 2 || (c[1] >> 4) == 6);
        if (!((narrow || wide) && (c[1] & 15) == 1)) qemu_plugin_register_vcpu_mem_cb(in, looks, QEMU_PLUGIN_CB_NO_REGS, QEMU_PLUGIN_MEM_RW, (void*)(intptr_t)b->f);
        if (i + 1 < n) continue;
        if ((c[0] & 15) == 5 || ((c[0] & 0xC0) == 0xC0 && !(c[0] & 15) && !(c[1] & 0xF0) && !c[2])) b->ends = 1;                      // call, callx
        else if (((c[0] == 0x80 || c[0] == 0x90) && !c[1] && !c[2]) || ((c[0] == 0x0D || c[0] == 0x1D) && c[1] == 0xF0)) b->ends = 2;       // ret, retw
    }
    for (int i = 0; i < REGS; i++) if (ready[i] > b->clocks) b->ready[i] = ready[i] - b->clocks, b->late = true;
    qemu_plugin_register_vcpu_tb_exec_cb(tb, runs, QEMU_PLUGIN_CB_NO_REGS, b);  // it stays for ever: there are some ten thousand of them
}

static char out[500];
static FILE* file(const char* name) { char t[600]; snprintf(t, sizeof t, "%s/%s", out, name); FILE* f = fopen(t, "w"); if (!f) fprintf(stderr, "slow: cannot write %s\n", t), exit(3); return f; }

static void over(qemu_plugin_id_t id, void* p)
{
    fclose(frames);
    FILE* f = file("functions.csv");
    for (int i = 0; i < fns; i++) for (int c = 0; c < CLASSES; c++) {
        const Cost *a = &fn[i].own[c], *b = &fn[i].with[c];
        if (a->work | b->work) fprintf(f, "%d", c), write_cost(f, a), write_cost(f, b), fprintf(f, ",%x,%u,%s\n", fn[i].at, fn[i].size, fn[i].name);
    }
    fclose(f), f = file("lines.csv");
    for (int i = 0; i < MISSING; i++) if (missing[i].n) fprintf(f, "%x,%u\n", missing[i].line << 6, missing[i].n);
    fclose(f);
}

QEMU_PLUGIN_EXPORT int qemu_plugin_install(qemu_plugin_id_t id, const qemu_info_t* info, int argc, char** argv)
{
    const char* names = NULL;
    for (int i = 0; i < argc; i++) {
        if (!strncmp(argv[i], "names=", 6)) names = argv[i] + 6;
        if (!strncmp(argv[i], "out=", 4)) snprintf(out, sizeof out, "%s", argv[i] + 4);
        if (!strncmp(argv[i], "others=", 7)) others = strtoull(argv[i] + 7, NULL, 10);
    }
    if (!names || !out[0]) { fprintf(stderr, "slow: names= and out= are needed\n"); return 1; }
    read_names(names);
    missing = calloc(MISSING, sizeof *missing), frames = file("frames.csv");
    qemu_plugin_register_vcpu_tb_trans_cb(id, translated);
    qemu_plugin_register_atexit_cb(id, over, NULL);
    return 0;
}
