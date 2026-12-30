// volume.cc - how the amplifier wants a loudness written
//
// Its driver asks here (volume.h says why). The linker sends it to us: components/boop/CMakeLists.txt
#include "volume.h"

#include "esp_codec_dev_vol.h"

extern "C" int __real_esp_codec_dev_vol_calc_reg(const esp_codec_dev_vol_range_t* range, float db);

extern "C" int __wrap_esp_codec_dev_vol_calc_reg(const esp_codec_dev_vol_range_t* range, float db)
{
    const bool amplifier = range->min_vol.vol == 0xC0 && !range->max_vol.vol;   // so aw88298.c hands it over. (Two of Espressif's other sound chips have the same range, and Boop has none of them)
    return amplifier ? boop_robot::volume_code(db) : __real_esp_codec_dev_vol_calc_reg(range, db);
}
