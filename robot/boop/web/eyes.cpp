// eyes.cpp - looks at all texts on the screen, the way a careful person would. Only for the tests.
//   crowd(0): how many pairs of texts touch each other     crowd(1): how many are cut off     crowd(2): how many are too pale to read
// It also prints what it finds. A text with the flag USER_1 is a neon sign inside a picture: it may go out for a moment.
#include <cstdio>
#include <cstring>

#include "ui.h"

using namespace boop;

namespace {
enum What { TOUCH, CUT, PALE };
struct Text { lv_area_t at; const char* text; bool cut, pale; float clear; };

struct Eyes {
    int what, n = 0, found = 0;
    Text all[90];

    static Ink color(lv_color_t c) { return Ink(c.red) << 16 | Ink(c.green) << 8 | c.blue; }

    static bool common(lv_area_t& to, const lv_area_t& a, const lv_area_t& b)   // the part that both have; false when there is none
    {
        to = {a.x1 > b.x1 ? a.x1 : b.x1, a.y1 > b.y1 ? a.y1 : b.y1, a.x2 < b.x2 ? a.x2 : b.x2, a.y2 < b.y2 ? a.y2 : b.y2};
        return to.x1 <= to.x2 && to.y1 <= to.y2;
    }

    void label(lv_obj_t* o, const lv_area_t& box, const lv_area_t& clip, Ink paper)
    {
        const char* text = lv_label_get_text(o);
        if (!text[0] || n >= 90) return;
        const lv_font_t* font = lv_obj_get_style_text_font(o, LV_PART_MAIN);
        const bool dots = lv_label_get_long_mode(o) == LV_LABEL_LONG_MODE_DOTS, icon = font == &icons_20 || font == &icons_28;
        const int w = lv_area_get_width(&box), size = int(strlen(text)), side = lv_obj_get_style_text_align(o, LV_PART_MAIN), line = font->line_height;
        const bool cut = dots && size > 3 && !strcmp(text + size - 3, "...");
        const float clear = contrast(color(lv_obj_get_style_text_color(o, LV_PART_MAIN)), paper);
        const bool pale = !lv_obj_has_flag(o, LV_OBJ_FLAG_USER_1) && clear < (icon || line > boop_20.line_height ? 3 : 4.5f);
        lv_point_t need;
        lv_text_get_size(&need, text, font, 0, 0, dots ? w : LV_COORD_MAX, LV_TEXT_FLAG_NONE);
        const int wide = need.x < w ? need.x : w, x = side == LV_TEXT_ALIGN_LEFT ? box.x1 : side == LV_TEXT_ALIGN_CENTER ? box.x1 + (w - wide) / 2 : box.x2 + 1 - wide;
        const int air = icon ? 0 : 2;                                           // pixels that belong to a text on both sides; an icon may stand closer
        lv_area_t at = {x - air, box.y1 + line / 5, x + wide - 1 + air, (box.y1 + need.y - 1 < box.y2 ? box.y1 + need.y - 1 : box.y2) - line / 5};         // letters do not fill their line
        if (common(at, at, clip)) all[n++] = {at, icon ? "an icon" : text, cut, pale, clear};
    }

    void look(lv_obj_t* o, const lv_area_t& clip, Ink paper)
    {
        lv_area_t box, seen;
        lv_obj_get_coords(o, &box);
        if (lv_obj_has_flag(o, LV_OBJ_FLAG_HIDDEN) || !common(seen, box, clip)) return;
        if (lv_obj_check_type(o, &lv_label_class)) { label(o, box, clip, paper); return; }
        if (lv_obj_get_style_bg_opa(o, LV_PART_MAIN) > LV_OPA_50) {
            paper = color(lv_obj_get_style_bg_color(o, LV_PART_MAIN));
            int left = 0;                                                       // what lies completely under it cannot be seen any more
            for (int i = 0; i < n; i++) {
                const lv_area_t& a = all[i].at;
                if (a.x1 < seen.x1 || a.y1 < seen.y1 || a.x2 > seen.x2 || a.y2 > seen.y2) all[left++] = all[i];
            }
            n = left;
        }
        for (uint32_t i = 0; i < lv_obj_get_child_count(o); i++) look(lv_obj_get_child(o, int(i)), seen, paper);
    }
};
}  // namespace

extern "C" __attribute__((export_name("crowd"))) int crowd(int what)
{
    static Eyes eyes;
    eyes.what = what, eyes.n = eyes.found = 0;
    lv_obj_t* screen = lv_screen_active();
    lv_obj_update_layout(screen);
    const int top = int(lv_obj_get_child_count(screen)) - 1;                    // a pop-up covers everything else
    eyes.look(lv_obj_get_child(screen, top), {0, 0, WIDE_PX - 1, HIGH_PX - 1}, Eyes::color(lv_obj_get_style_bg_color(screen, LV_PART_MAIN)));
    if (what == TOUCH) for (int i = 0; i < eyes.n; i++) for (int j = i + 1; j < eyes.n; j++) {
        lv_area_t both;
        if (Eyes::common(both, eyes.all[i].at, eyes.all[j].at)) eyes.found++, printf("touch: %s | %s\n", eyes.all[i].text, eyes.all[j].text);
    }
    for (int i = 0; i < eyes.n; i++) {
        const Text& t = eyes.all[i];
        if (what == CUT && t.cut) eyes.found++, printf("cut: %s\n", t.text);
        if (what == PALE && t.pale) eyes.found++, printf("pale: %s %.1f\n", t.text, double(t.clear));
    }
    fflush(stdout);
    return eyes.found;
}
