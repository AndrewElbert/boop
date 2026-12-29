// light_sensor.cc - see light_sensor.h
#include "light_sensor.h"

#include "esp_log.h"

namespace boop_robot {
namespace {
constexpr uint8_t CONTROL = 0x80, NEARNESS = 0x81, RATE = 0x85, PART = 0x86, MAKER = 0x87, VALUES = 0x88, STATUS = 0x8C;
constexpr int WAIT = 30;                                    // milliseconds for an answer
constexpr int64_t MS = 1000;
}  // namespace

bool LightSensor::read(uint8_t from, uint8_t* to, int n) { return i2c_master_transmit_receive(sensor_, &from, 1, to, size_t(n), WAIT) == ESP_OK; }

bool LightSensor::write(uint8_t to, uint8_t value)
{
    const uint8_t both[] = {to, value};
    return i2c_master_transmit(sensor_, both, 2, WAIT) == ESP_OK;
}

void LightSensor::update(int64_t now)
{
    if (!bus_ || now < next_) return;
    uint8_t b[4];
    switch (step_) {
        case LOST:
            next_ = now + 5000 * MS;
            if (++tries_ > 5) { bus_ = nullptr; ESP_LOGW("boop", "no light sensor, so the clock says when it is night"); return; }
            if (!sensor_) {
                i2c_device_config_t c = {};
                c.dev_addr_length = I2C_ADDR_BIT_LEN_7, c.device_address = 0x23, c.scl_speed_hz = 400000;
                if (i2c_master_bus_add_device(bus_, &c, &sensor_) != ESP_OK) { sensor_ = nullptr; return; }
            }
            if (!read(PART, b, 2) || b[0] != 0x92 || b[1] != 0x05) return;      // somebody else lives at this address
            if (write(CONTROL, 0x02)) step_ = RESET, next_ = now + 20 * MS;
            return;
        case RESET:
            next_ = now + 1000 * MS;                                            // the first result is only half a measurement
            // no measuring of distances (it would blink with infrared light), 400 ms of light every 500 ms, and the most sensitive range: up to about 600 lux
            step_ = read(CONTROL, b, 1) && !(b[0] & 2) && write(NEARNESS, 0) && write(RATE, 0x1B) && write(CONTROL, 0x1D) ? ON : LOST;
            return;
        case ON:
            next_ = now + 500 * MS;
            if (!read(STATUS, b, 1)) { step_ = LOST, works_ = false, bright_ = -1; return; }
            if (!(b[0] & 0x04)) return;                                         // nothing new
            const bool valid = !(b[0] & 0x80);
            if (!read(VALUES, b, 4) || !valid) return;                          // all four, or the next measurement does not start
            bright_ = b[3] << 8 | b[2], works_ = true, tries_ = 0;
            below_ = bright_ < low_ ? below_ + 1 : 0, above_ = bright_ > high_ ? above_ + 1 : 0;
            if (below_ >= 10) dark_ = true;
            if (above_ >= 4) dark_ = false;
            return;
    }
}

}  // namespace boop_robot
