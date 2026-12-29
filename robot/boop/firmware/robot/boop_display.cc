// boop_display.cc - see boop_display.h
#include "boop_display.h"

#include <cstring>

#include "assets/lang_config.h"
#include "boop_robot.h"
#include "hal/board/hal_bridge.h"

void BoopDisplay::SetupUI()
{
    if (setup_ui_called_) return;
    Display::SetupUI();
    DisplayLockGuard lock(this);
    preview_image_ = lv_image_create(lv_layer_top());                           // what the camera sees, on top of Boop's screen
    lv_obj_set_size(preview_image_, width_, height_);
    lv_obj_center(preview_image_);
    lv_obj_add_flag(preview_image_, LV_OBJ_FLAG_HIDDEN);
    boop_robot::begin(display_, panel_io_);
}

void BoopDisplay::SetStatus(const char* status)
{
    hal_bridge::standby(!strcmp(status, Lang::Strings::STANDBY));
    boop_robot::status(status);
}

void BoopDisplay::SetPreviewImage(std::unique_ptr<LvglImage> image)
{
    const bool on = image != nullptr;
    if (on) boop_robot::photo(true);
    StackChanAvatarDisplay::SetPreviewImage(std::move(image));                  // it goes away by itself after six seconds, and comes through here again
    if (!on) boop_robot::photo(false);
}

void BoopDisplay::SetEmotion(const char* emotion) { boop_robot::feel(emotion); }
void BoopDisplay::SetChatMessage(const char* role, const char* content) { boop_robot::words(role, content); }
void BoopDisplay::ShowNotification(const char* notification, int) { boop_robot::news(notification); }
void BoopDisplay::SetPowerSaveMode(bool on) { boop_robot::nap(on); }
