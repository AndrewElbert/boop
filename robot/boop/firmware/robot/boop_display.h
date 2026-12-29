// boop_display.h - M5Stack's display, but with Boop's face. Everything it is told goes on to boop_robot.h.
#pragma once
#include "hal/board/stackchan_display.h"

class BoopDisplay : public StackChanAvatarDisplay {
public:
    using StackChanAvatarDisplay::StackChanAvatarDisplay;
    void SetupUI() override;
    void SetStatus(const char* status) override;
    void SetEmotion(const char* emotion) override;
    void SetChatMessage(const char* role, const char* content) override;
    void ClearChatMessages() override {}
    void SetPreviewImage(std::unique_ptr<LvglImage> image) override;
    void SetTheme(Theme*) override {}
    void ShowNotification(const char* notification, int duration_ms = 3000) override;
    void SetPowerSaveMode(bool on) override;
};
