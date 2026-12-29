// light_sensor.h - how bright the room is.
//
// Next to the camera sits an LTR-553. M5Stack's software never uses it, but Boop wants to know when somebody switches the light off.
// The facts come from the data sheet. The two limits stand in components/boop/tune.h, and the pulse reports the number.
#pragma once
#include <atomic>
#include <cstdint>

#include "driver/i2c_master.h"
#include "tune.h"

namespace boop_robot {

class LightSensor {
public:
    void begin(i2c_master_bus_handle_t bus) { bus_ = bus; }
    void update(int64_t now);                               // often, always from the same task, with microseconds. It never waits longer than for a few bytes
    bool works() const { return works_; }
    bool dark() const { return dark_; }
    int bright() const { return bright_; }                  // 0 to 65535, -1: not known
    void limits(int dark, int light) { low_ = dark, high_ = light; }         // from any task. Below the first for 5 seconds it is dark, above the second for 2 seconds it is not

private:
    bool read(uint8_t from, uint8_t* to, int n);
    bool write(uint8_t to, uint8_t value);

    std::atomic<int> low_{boop::Tune{}.light[0]}, high_{boop::Tune{}.light[1]};
    i2c_master_bus_handle_t bus_ = nullptr;
    i2c_master_dev_handle_t sensor_ = nullptr;
    enum { LOST, RESET, ON } step_ = LOST;
    int64_t next_ = 0;
    int tries_ = 0, below_ = 0, above_ = 0, bright_ = -1;
    bool works_ = false, dark_ = false;
};

}  // namespace boop_robot
