#include "qivisystemui.h"
#include <windows.h>

namespace {
const qint32 kBenchCanvasWidth = 768;
const qint32 kBenchCanvasHeight = 1024;
const quint32 kBenchExpandedLayoutState = 3;

BOOL CALLBACK findOwnWindow(HWND w, LPARAM out)
{
    DWORD pid = 0;
    GetWindowThreadProcessId(w, &pid);
    if (pid != GetCurrentProcessId() || !IsWindowVisible(w))
        return TRUE;
    *reinterpret_cast<HWND *>(out) = w;
    return FALSE;
}
}

QIVIBuiltInSystemUI::QIVIBuiltInSystemUI()
    : QObject(0), m_receiver(0), m_sender(0), m_converter(0)
{
}

QIVIBuiltInSystemUI::~QIVIBuiltInSystemUI()
{
}

SystemUI_StartUpInfo QIVIBuiltInSystemUI::requestGetStartUpInformation() const
{
    SystemUI_StartUpInfo info = {0, 0, 0, 0};
    info.appCategory = static_cast<quint32>(ApplicationCategoryOther);
    info.audioPriority = static_cast<quint32>(AudioOutputInfotainmentOther);
    return info;
}

SystemUI_LayoutInfo QIVIBuiltInSystemUI::getWidgetAttribute() const
{
    SystemUI_LayoutInfo layout = {0, 0, 0, 0, 0, 0, 0};
    layout.width = kBenchCanvasWidth;
    layout.height = kBenchCanvasHeight;
    layout.layoutState = kBenchExpandedLayoutState;
    return layout;
}

void QIVIBuiltInSystemUI::requestSwitchImageOperationOnTile(bool)
{
}

// The IHU shell gives the app the whole canvas. On the bench, push the CE title
// bar and borders off-screen: Qt caches the frame size, so removing the frame
// would leave its geometry and click positions wrong.
void QIVIBuiltInSystemUI::requestFullScreenView() const
{
    HWND w = 0;
    EnumWindows(findOwnWindow, reinterpret_cast<LPARAM>(&w));
    if (!w)
        return;
    RECT frame = {0, 0, GetSystemMetrics(SM_CXSCREEN), GetSystemMetrics(SM_CYSCREEN)};
    AdjustWindowRectEx(&frame, GetWindowLong(w, GWL_STYLE), FALSE, GetWindowLong(w, GWL_EXSTYLE));
    SetWindowPos(w, HWND_TOPMOST, frame.left, frame.top, frame.right - frame.left, frame.bottom - frame.top, 0);
}

void QIVIBuiltInSystemUI::requestPageGroupView(bool)
{
}

void QIVIBuiltInSystemUI::reportPageGroupViewDeactivation() const
{
}

void QIVIBuiltInSystemUI::reportWillSetWidgetStateCompleted(PausingResult) const
{
}

void QIVIBuiltInSystemUI::reportDidSetWidgetStateCompleted(DrawingResult) const
{
}
