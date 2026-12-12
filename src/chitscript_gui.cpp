#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#include <commctrl.h>
#include <commdlg.h>
#include <richedit.h>
#include <dwmapi.h>
#include <string>
#include <vector>
#include <fstream>
#include <sstream>
#include <filesystem>
#include <unordered_set>

namespace fs = std::filesystem;

#define IDC_TAB         1001
#define IDC_PATH_EDIT   1002
#define IDC_BTN_NEW     1003
#define IDC_BTN_OPEN    1004
#define IDC_BTN_SAVE    1005
#define IDC_CODE_EDIT   1006
#define IDC_LOG_EDIT    1007
#define IDC_BTN_FMT     1008
#define IDC_BTN_LINT    1009
#define IDC_BTN_AUDIT   1010
#define IDC_BTN_EMIT    1011
#define IDC_BTN_BUILD   1012
#define IDC_BTN_DEV     1013
#define IDC_BTN_DOCTOR  1014
#define IDC_LIVE_EDIT   1015
#define IDC_BTN_RELOAD  1016
#define IDC_LUA_INJECT  1017
#define IDC_BTN_INJECT  1018
#define IDC_BTN_PACK    1019
#define IDC_CFG_EDIT    1020
#define IDC_OMWLOG_EDIT 1021
#define IDC_STATUS_BAR  1022
#define IDC_BTN_AUTOFIX 1023
#define IDC_PLG_LIST    1024
#define IDC_BTN_TOGGLE  1025
#define IDC_BTN_PING    1026
#define IDC_CON_INPUT   1027
#define IDC_BTN_CONSOLE 1028

static HWND g_hWnd = nullptr, g_hTab = nullptr, g_hPath = nullptr, g_hCode = nullptr, g_hLog = nullptr;
static HWND g_hBtnNew = nullptr, g_hBtnOpen = nullptr, g_hBtnSave = nullptr;
static HWND g_hBtnFmt = nullptr, g_hBtnLint = nullptr, g_hBtnAudit = nullptr, g_hBtnEmit = nullptr;
static HWND g_hBtnBuild = nullptr, g_hBtnDev = nullptr, g_hBtnDoctor = nullptr;
static HWND g_hLive = nullptr, g_hBtnReload = nullptr, g_hLuaInj = nullptr, g_hBtnInj = nullptr;
static HWND g_hPlgList = nullptr, g_hBtnToggle = nullptr, g_hBtnPing = nullptr, g_hConIn = nullptr, g_hBtnCon = nullptr;
static int g_activeTab = 0;
static HWND g_hBtnPack = nullptr, g_hCfg = nullptr, g_hOmwLog = nullptr, g_hStatus = nullptr, g_hBtnAutofix = nullptr;
static WNDPROC g_origCodeProc = nullptr;
static UINT g_findMsg = 0;
static FINDREPLACEA g_fr{};
static char g_findBuf[128]{};
static HFONT g_hUiFont = nullptr, g_hCodeFont = nullptr;
static HBRUSH g_hBgBrush = nullptr, g_hEditBrush = nullptr;
static bool g_isHighlighting = false;

static std::string GetWinText(HWND h) {
    int len = GetWindowTextLengthA(h);
    std::string s((size_t)len + 1, '\0');
    if (len > 0) GetWindowTextA(h, s.data(), len + 1);
    s.resize((size_t)len);
    return s;
}

static void AppendLog(const std::string& msg) {
    std::string norm;
    for (char c : msg) {
        if (c == '\n') norm += "\r\n";
        else if (c != '\r') norm += c;
    }
    if (!norm.empty() && norm.back() != '\n') norm += "\r\n";
    int len = GetWindowTextLengthA(g_hLog);
    SendMessageA(g_hLog, EM_SETSEL, (WPARAM)len, (LPARAM)len);
    SendMessageA(g_hLog, EM_REPLACESEL, FALSE, (LPARAM)norm.c_str());
}

static void SetRangeColor(HWND hRich, LONG start, LONG end, COLORREF col) {
    CHARRANGE cr{ start, end };
    SendMessageA(hRich, EM_EXSETSEL, 0, (LPARAM)&cr);
    CHARFORMATA cf{};
    cf.cbSize = sizeof(cf);
    cf.dwMask = CFM_COLOR;
    cf.crTextColor = col;
    SendMessageA(hRich, EM_SETCHARFORMAT, SCF_SELECTION, (LPARAM)&cf);
}

static void HighlightChitSyntax() {
    if (!g_hCode || g_isHighlighting) return;
    g_isHighlighting = true;
    SendMessageA(g_hCode, WM_SETREDRAW, FALSE, 0);

    CHARRANGE savedSel{};
    SendMessageA(g_hCode, EM_EXGETSEL, 0, (LPARAM)&savedSel);
    POINT scrollPt{};
    SendMessageA(g_hCode, EM_GETSCROLLPOS, 0, (LPARAM)&scrollPt);

    std::string text = GetWinText(g_hCode);
    std::string clean;
    for (char c : text) if (c != '\r') clean += c;

    SetRangeColor(g_hCode, 0, (LONG)clean.size(), RGB(230, 237, 243));

    static const std::unordered_set<std::string> kws = {
        "mod", "version", "import", "from", "include", "class", "def", "return",
        "if", "elif", "else", "for", "in", "while", "guard", "say", "state",
        "match", "case", "const", "enum", "unless", "until", "repeat", "break", "spawn", "sound", "vfx", "give", "take", "heal", "banner", "damage", "knockback", "push", "shake", "rumble", "hitstop", "restore_magicka", "restore_fatigue", "teleport", "set_scale", "notify", "log", "broadcast", "cap_fps", "once", "cooldown", "after", "until", "forever", "slowmo", "normal_time", "stop_music", "hud_clear_all", "bench_start", "bench_end", "borderless", "windowed", "gc_step", "set_time_scale", "advance_time", "set_hour", "set_weather", "play_music", "kill", "resurrect", "calm", "flee", "follow", "attack_target", "add_spell", "remove_spell", "set_attr", "set_skill", "add_item", "remove_item", "equip_item", "add_gold", "spend_gold", "toast", "hud_text", "hud_bar", "hud_clear", "emit", "emit_global", "slowmo_25", "slowmo_50", "turbo_time", "dawn", "noon", "dusk", "midnight", "clear_weather", "rain_weather", "storm_weather", "ash_weather", "blight_weather", "snow_weather", "unequip_all", "show_hud", "hide_hud", "bleed", "cripple", "sunder", "absorb_health", "absorb_magicka", "absorb_fatigue", "cleave", "chain_lightning", "ignite", "frost_slow", "shock_stun", "execute", "disarm", "stagger", "and", "or", "not", "True", "False", "None", "self"
    };
    static const std::unordered_set<std::string> natives = { "cpp_native", "raw_lua" };
    static const std::unordered_set<std::string> stdmods = {
        "math", "entity", "combat", "world", "native", "events", "ui", "inventory", "cpp", "player", "ray", "camera", "input", "time", "target", "shader", "ai", "magic", "alchemy"
    };

    LONG n = (LONG)clean.size();
    LONG i = 0;
    while (i < n) {
        if (clean[i] == '#' || (clean[i] == '/' && i + 1 < n && clean[i + 1] == '/')) {
            LONG start = i;
            while (i < n && clean[i] != '\n') i++;
            SetRangeColor(g_hCode, start, i, RGB(139, 148, 158));
        } else if (clean[i] == '"' || clean[i] == '\'') {
            char q = clean[i];
            LONG start = i++;
            while (i < n && clean[i] != '\n') {
                if (clean[i] == '\\' && i + 1 < n) { i += 2; continue; }
                if (clean[i] == q) { i++; break; }
                i++;
            }
            SetRangeColor(g_hCode, start, i, RGB(165, 214, 255));
        } else if (std::isalpha((unsigned char)clean[i]) || clean[i] == '_') {
            LONG start = i;
            while (i < n && (std::isalnum((unsigned char)clean[i]) || clean[i] == '_')) i++;
            std::string tok = clean.substr((size_t)start, (size_t)(i - start));
            if (tok == "on" || tok == "every") SetRangeColor(g_hCode, start, i, RGB(121, 192, 255));
            else if (natives.count(tok)) SetRangeColor(g_hCode, start, i, RGB(210, 168, 255));
            else if (kws.count(tok)) SetRangeColor(g_hCode, start, i, RGB(255, 123, 114));
            else if (stdmods.count(tok)) SetRangeColor(g_hCode, start, i, RGB(126, 231, 135));
        } else if (std::isdigit((unsigned char)clean[i])) {
            LONG start = i;
            while (i < n && (std::isalnum((unsigned char)clean[i]) || clean[i] == '.')) i++;
            SetRangeColor(g_hCode, start, i, RGB(121, 192, 255));
        } else {
            i++;
        }
    }

    SendMessageA(g_hCode, EM_EXSETSEL, 0, (LPARAM)&savedSel);
    SendMessageA(g_hCode, EM_SETSCROLLPOS, 0, (LPARAM)&scrollPt);
    SendMessageA(g_hCode, WM_SETREDRAW, TRUE, 0);
    InvalidateRect(g_hCode, nullptr, FALSE);
    g_isHighlighting = false;
}
static void LoadChitFileToEditor(const fs::path& p) {
    if (!fs::exists(p)) return;
    SetWindowTextA(g_hPath, p.string().c_str());
    std::ifstream f(p, std::ios::binary);
    std::string raw((std::istreambuf_iterator<char>(f)), std::istreambuf_iterator<char>());
    if (raw.size() >= 3 && (unsigned char)raw[0] == 0xEF && (unsigned char)raw[1] == 0xBB && (unsigned char)raw[2] == 0xBF) {
        raw.erase(0, 3);
    }
    std::string crlf;
    for (char c : raw) {
        if (c == '\n') crlf += "\r\n";
        else if (c != '\r') crlf += c;
    }
    SetWindowTextA(g_hCode, crlf.c_str());
    HighlightChitSyntax();
    AppendLog("[LOADED] " + p.string());
}

static bool SaveEditorToFile() {
    std::string pStr = GetWinText(g_hPath);
    if (pStr.empty()) return false;
    std::string code = GetWinText(g_hCode);
    std::string lf;
    for (char c : code) {
        if (c != '\r') lf += c;
    }
    if (!lf.empty() && lf.back() != '\n') lf += '\n';
    std::ofstream f(pStr, std::ios::binary);
    if (!f) {
        AppendLog("[ERR] Could not write " + pStr);
        return false;
    }
    f.write(lf.data(), (std::streamsize)lf.size());
    AppendLog("[SAVED] " + pStr);
    return true;
}

static fs::path ResolveChitExe() {
    char exeBuf[MAX_PATH]{};
    GetModuleFileNameA(nullptr, exeBuf, MAX_PATH);
    fs::path dir = fs::path(exeBuf).parent_path();
    if (fs::exists(dir / "chitlang.exe")) return dir / "chitlang.exe";
    if (fs::exists(dir / "dist" / "chitlang.exe")) return dir / "dist" / "chitlang.exe";
    return "chitlang.exe";
}

static void DrawModernButton(const DRAWITEMSTRUCT* dis) {
    if (!dis) return;
    HDC hdc = dis->hDC;
    RECT rc = dis->rcItem;
    char text[128]{};
    GetWindowTextA(dis->hwndItem, text, sizeof(text));
    std::string lbl(text);
    bool pressed = (dis->itemState & ODS_SELECTED) != 0;
    bool focused = (dis->itemState & ODS_FOCUS) != 0;
    COLORREF bg = RGB(33, 38, 45), border = RGB(56, 62, 71), fg = RGB(230, 237, 243);
    if (lbl.find("Modlist Health") != std::string::npos || lbl.find("Quick Health") != std::string::npos || lbl.find("Auto-Fix") != std::string::npos || lbl.find("Build") != std::string::npos) {
        bg = pressed ? RGB(26, 107, 45) : RGB(35, 134, 54);
        border = RGB(63, 185, 80);
        fg = RGB(255, 255, 255);
    } else if (lbl.find("Live") != std::string::npos || lbl.find("Audit") != std::string::npos || lbl.find("Package") != std::string::npos || lbl.find("Inject") != std::string::npos) {
        bg = pressed ? RGB(24, 83, 173) : RGB(31, 111, 235);
        border = RGB(88, 166, 255);
        fg = RGB(255, 255, 255);
    } else if (pressed) {
        bg = RGB(48, 54, 61);
    }
    if (focused) border = RGB(121, 192, 255);
    HBRUSH fillBg = CreateSolidBrush(RGB(13, 17, 23));
    FillRect(hdc, &rc, fillBg);
    DeleteObject(fillBg);
    HBRUSH br = CreateSolidBrush(bg);
    HPEN pen = CreatePen(PS_SOLID, 1, border);
    HGDIOBJ oldBr = SelectObject(hdc, br);
    HGDIOBJ oldPen = SelectObject(hdc, pen);
    RoundRect(hdc, rc.left, rc.top, rc.right, rc.bottom, 6, 6);
    SelectObject(hdc, oldBr);
    SelectObject(hdc, oldPen);
    DeleteObject(br);
    DeleteObject(pen);
    SetBkMode(hdc, TRANSPARENT);
    SetTextColor(hdc, fg);
    HFONT fnt = (HFONT)SendMessageA(dis->hwndItem, WM_GETFONT, 0, 0);
    HGDIOBJ oldFnt = fnt ? SelectObject(hdc, fnt) : nullptr;
    DrawTextA(hdc, text, -1, &rc, DT_CENTER | DT_VCENTER | DT_SINGLELINE);
    if (oldFnt) SelectObject(hdc, oldFnt);
}
struct DetectedProfile { std::string label; fs::path modsDir, cfgPath; };
static std::vector<DetectedProfile> EnumerateOpenMWProfiles() {
    std::vector<DetectedProfile> list;
    for (const auto& r : { R"(C:\Modlists)", R"(C:\Games)", R"(D:\Modlists)", R"(D:\Games)" }) {
        if (!fs::exists(r) || !fs::is_directory(r)) continue;
        for (const auto& e : fs::directory_iterator(r, fs::directory_options::skip_permission_denied)) {
            if (!e.is_directory() || !fs::exists(e.path() / "mods") || !fs::exists(e.path() / "profiles")) continue;
            for (const auto& p : fs::directory_iterator(e.path() / "profiles", fs::directory_options::skip_permission_denied)) {
                if (fs::exists(p.path() / "openmw.cfg")) list.push_back({ e.path().filename().string() + " [" + p.path().filename().string() + "]", e.path() / "mods", p.path() / "openmw.cfg" });
            }
        }
    }
    if (const char* up = std::getenv("USERPROFILE")) {
        fs::path docCfg = fs::path(up) / "Documents" / "My Games" / "OpenMW" / "openmw.cfg";
        if (fs::exists(docCfg)) list.push_back({ "Standard OpenMW (My Games\\OpenMW)", fs::path(R"(C:\OpenMW 0.51.0)"), docCfg });
    }
    if (fs::exists(R"(C:\OpenMW 0.51.0\openmw.cfg)")) list.push_back({ "Portable OpenMW 0.51.0", fs::path(R"(C:\OpenMW 0.51.0)"), fs::path(R"(C:\OpenMW 0.51.0\openmw.cfg)") });
    return list;
}
static std::string RunDoctorProcess(const fs::path& modsDir, const fs::path& cfgPath, const std::string& flags) {
    fs::path exe = ResolveChitExe(), rep = exe.parent_path() / "CHITSCRIPT_DOCTOR_REPORT.md";
    std::string cmd = "\"" + exe.string() + "\" doctor \"" + modsDir.string() + "\" \"" + cfgPath.string() + "\" \"" + rep.string() + "\"" + flags;
    AppendLog("> " + cmd);
    SECURITY_ATTRIBUTES sa{ sizeof(sa), nullptr, TRUE }; HANDLE hR = nullptr, hW = nullptr;
    if (!CreatePipe(&hR, &hW, &sa, 0)) return "";
    SetHandleInformation(hR, HANDLE_FLAG_INHERIT, 0);
    STARTUPINFOA si{}; si.cb = sizeof(si); si.dwFlags = STARTF_USESTDHANDLES | STARTF_USESHOWWINDOW; si.wShowWindow = SW_HIDE; si.hStdOutput = hW; si.hStdError = hW;
    PROCESS_INFORMATION pi{}; std::vector<char> cb(cmd.begin(), cmd.end()); cb.push_back('\0'); std::string out;
    if (CreateProcessA(nullptr, cb.data(), nullptr, nullptr, TRUE, CREATE_NO_WINDOW, nullptr, nullptr, &si, &pi)) {
        CloseHandle(hW); char buf[512]; DWORD n = 0;
        while (ReadFile(hR, buf, sizeof(buf) - 1, &n, nullptr) && n > 0) { buf[n] = '\0'; out += buf; }
        WaitForSingleObject(pi.hProcess, 30000); CloseHandle(pi.hProcess); CloseHandle(pi.hThread);
        if (!out.empty()) AppendLog(out);
    } else CloseHandle(hW);
    CloseHandle(hR); return out;
}
struct HealthWizardState { std::vector<DetectedProfile> profiles; HWND hCombo = nullptr, hLbl = nullptr; fs::path cMods, cCfg; bool useCustom = false, done = false; };
static LRESULT CALLBACK HealthWizardProc(HWND hDlg, UINT msg, WPARAM wp, LPARAM lp) {
    auto* st = reinterpret_cast<HealthWizardState*>(GetWindowLongPtrA(hDlg, GWLP_USERDATA));
    if (msg == WM_CREATE) {
        st = reinterpret_cast<HealthWizardState*>(reinterpret_cast<CREATESTRUCTA*>(lp)->lpCreateParams);
        SetWindowLongPtrA(hDlg, GWLP_USERDATA, (LONG_PTR)st);
        BOOL dm = TRUE; DwmSetWindowAttribute(hDlg, 20, &dm, sizeof(dm)); CreateWindowExA(0, "STATIC", "Select OpenMW / MO2 / Wabbajack Modlist:", WS_CHILD | WS_VISIBLE, 14, 12, 480, 18, hDlg, nullptr, nullptr, nullptr);
        st->hCombo = CreateWindowExA(0, "COMBOBOX", "", WS_CHILD | WS_VISIBLE | CBS_DROPDOWNLIST | WS_VSCROLL, 14, 34, 386, 180, hDlg, (HMENU)2001, nullptr, nullptr);
        CreateWindowExA(0, "BUTTON", "Browse...", WS_CHILD | WS_VISIBLE | BS_OWNERDRAW, 408, 33, 88, 25, hDlg, (HMENU)2002, nullptr, nullptr);
        st->hLbl = CreateWindowExA(0, "STATIC", "", WS_CHILD | WS_VISIBLE | SS_PATHELLIPSIS, 14, 66, 482, 34, hDlg, nullptr, nullptr, nullptr);
        CreateWindowExA(0, "BUTTON", "Quick Health Scan (0.2s)", WS_CHILD | WS_VISIBLE | BS_OWNERDRAW, 14, 112, 166, 32, hDlg, (HMENU)2003, nullptr, nullptr);
        CreateWindowExA(0, "BUTTON", "Scan && Auto-Fix (--fix)", WS_CHILD | WS_VISIBLE | BS_OWNERDRAW, 188, 112, 166, 32, hDlg, (HMENU)2004, nullptr, nullptr);
        CreateWindowExA(0, "BUTTON", "Deep Full Re-Scan", WS_CHILD | WS_VISIBLE | BS_OWNERDRAW, 362, 112, 134, 32, hDlg, (HMENU)2005, nullptr, nullptr);
        for (const auto& p : st->profiles) SendMessageA(st->hCombo, CB_ADDSTRING, 0, (LPARAM)p.label.c_str());
        if (!st->profiles.empty()) { SendMessageA(st->hCombo, CB_SETCURSEL, 0, 0); SetWindowTextA(st->hLbl, ("Mods: " + st->profiles[0].modsDir.string() + "\nConfig: " + st->profiles[0].cfgPath.string()).c_str()); }
        else SetWindowTextA(st->hLbl, "Click Browse... to select openmw.cfg");
        EnumChildWindows(hDlg, [](HWND c, LPARAM f) -> BOOL { SendMessageA(c, WM_SETFONT, f, TRUE); return TRUE; }, (LPARAM)g_hUiFont);
        return 0;
    } else if (msg == WM_DRAWITEM) { DrawModernButton(reinterpret_cast<const DRAWITEMSTRUCT*>(lp)); return TRUE; } else if (msg == WM_CTLCOLORSTATIC) { HDC hdc = (HDC)wp; SetTextColor(hdc, RGB(230, 237, 243)); SetBkColor(hdc, RGB(13, 17, 23)); return (LRESULT)g_hBgBrush; } else if (msg == WM_COMMAND && st) {
        int id = LOWORD(wp);
        if (id == 2001 && HIWORD(wp) == CBN_SELCHANGE) {
            int i = (int)SendMessageA(st->hCombo, CB_GETCURSEL, 0, 0);
            if (i >= 0 && i < (int)st->profiles.size()) { st->useCustom = false; SetWindowTextA(st->hLbl, ("Mods: " + st->profiles[i].modsDir.string() + "\nConfig: " + st->profiles[i].cfgPath.string()).c_str()); }
        } else if (id == 2002) {
            char fb[MAX_PATH]{}; OPENFILENAMEA ofn{}; ofn.lStructSize = sizeof(ofn); ofn.hwndOwner = hDlg; ofn.lpstrFilter = "openmw.cfg\0openmw.cfg\0All\0*.*\0"; ofn.lpstrFile = fb; ofn.nMaxFile = MAX_PATH; ofn.Flags = OFN_FILEMUSTEXIST;
            if (GetOpenFileNameA(&ofn)) { st->cCfg = fs::path(fb); fs::path m = st->cCfg.parent_path().parent_path().parent_path() / "mods"; st->cMods = fs::exists(m) ? m : st->cCfg.parent_path(); st->useCustom = true; SetWindowTextA(st->hLbl, ("Mods: " + st->cMods.string() + "\nConfig: " + st->cCfg.string()).c_str()); }
        } else if (id == 2003 || id == 2004 || id == 2005) {
            fs::path mD, cF;
            if (st->useCustom) { mD = st->cMods; cF = st->cCfg; }
            else { int i = (int)SendMessageA(st->hCombo, CB_GETCURSEL, 0, 0); if (i >= 0 && i < (int)st->profiles.size()) { mD = st->profiles[i].modsDir; cF = st->profiles[i].cfgPath; } }
            if (!cF.empty()) {
                std::string out = RunDoctorProcess(mD, cF, (id == 2004) ? " --fix" : ((id == 2005) ? " --full" : ""));
                size_t sp = out.rfind("[DOCTOR] Scanned");
                MessageBoxA(hDlg, (sp != std::string::npos ? out.substr(sp) : "Scan complete. See Output Log & CHITSCRIPT_DOCTOR_REPORT.md.").c_str(), "ChitScript Modlist Health Check", MB_OK | MB_ICONINFORMATION);
                st->done = true; DestroyWindow(hDlg);
            }
        }
    } else if (msg == WM_CLOSE) { if (st) st->done = true; DestroyWindow(hDlg); return 0; }
    return DefWindowProcA(hDlg, msg, wp, lp);
}
static void ShowModlistHealthWizard(HWND parent) {
    WNDCLASSA wc{}; wc.lpfnWndProc = HealthWizardProc; wc.hInstance = GetModuleHandleA(nullptr); wc.lpszClassName = "ChitHealthWizardDlg"; wc.hbrBackground = CreateSolidBrush(RGB(13, 17, 23));
    RegisterClassA(&wc); HealthWizardState st; st.profiles = EnumerateOpenMWProfiles();
    RECT rc{}; GetWindowRect(parent, &rc); int w = 520, h = 195;
    EnableWindow(parent, FALSE);
    CreateWindowExA(WS_EX_DLGMODALFRAME, "ChitHealthWizardDlg", "ChitScript - One-Click Modlist Health Check", WS_POPUP | WS_CAPTION | WS_SYSMENU | WS_VISIBLE, rc.left + ((rc.right - rc.left) - w) / 2, rc.top + ((rc.bottom - rc.top) - h) / 2, w, h, parent, nullptr, wc.hInstance, &st);
    MSG msg{}; while (!st.done && GetMessageA(&msg, nullptr, 0, 0)) { TranslateMessage(&msg); DispatchMessageA(&msg); }
    EnableWindow(parent, TRUE); SetForegroundWindow(parent);
}
static void RunChitCommand(const std::string& subcmd, bool reloadAfter = false) {
    if (subcmd != "doctor" && !SaveEditorToFile()) return;
    fs::path exe = ResolveChitExe();
    std::string fileArg = GetWinText(g_hPath);
    std::string cmd = "\"" + exe.string() + "\" " + subcmd;
    if (subcmd != "doctor") { cmd += " \"" + fileArg + "\""; } else { fs::path mDir = R"(C:\OpenMW 0.51.0)", cFile = R"(C:\OpenMW 0.51.0\openmw.cfg)"; for (const auto& r : {R"(C:\Modlists)", R"(C:\Games)", R"(D:\Modlists)", R"(D:\Games)"}) { if (!fs::exists(r)) continue; for (const auto& e : fs::directory_iterator(r, fs::directory_options::skip_permission_denied)) { if (e.is_directory() && fs::exists(e.path() / "mods") && fs::exists(e.path() / "profiles")) { for (const auto& p : fs::directory_iterator(e.path() / "profiles", fs::directory_options::skip_permission_denied)) { if (fs::exists(p.path() / "openmw.cfg")) { mDir = e.path() / "mods"; cFile = p.path() / "openmw.cfg"; break; } } } } } fs::path rOut = exe.parent_path() / "CHITSCRIPT_DOCTOR_REPORT.md"; cmd += " \"" + mDir.string() + "\" \"" + cFile.string() + "\" \"" + rOut.string() + "\""; if (GetAsyncKeyState(VK_SHIFT) & 0x8000) cmd += " --full"; }
    AppendLog("> " + cmd);

    SECURITY_ATTRIBUTES sa{ sizeof(sa), nullptr, TRUE };
    HANDLE hRead = nullptr, hWrite = nullptr;
    if (!CreatePipe(&hRead, &hWrite, &sa, 0)) return;
    SetHandleInformation(hRead, HANDLE_FLAG_INHERIT, 0);

    STARTUPINFOA si{};
    si.cb = sizeof(si);
    si.dwFlags = STARTF_USESTDHANDLES | STARTF_USESHOWWINDOW;
    si.wShowWindow = SW_HIDE;
    si.hStdOutput = hWrite;
    si.hStdError = hWrite;

    PROCESS_INFORMATION pi{};
    std::vector<char> cmdBuf(cmd.begin(), cmd.end());
    cmdBuf.push_back('\0');
    if (CreateProcessA(nullptr, cmdBuf.data(), nullptr, nullptr, TRUE, CREATE_NO_WINDOW, nullptr, nullptr, &si, &pi)) {
        CloseHandle(hWrite);
        char buf[512];
        DWORD n = 0;
        std::string out;
        while (ReadFile(hRead, buf, sizeof(buf) - 1, &n, nullptr) && n > 0) {
            buf[n] = '\0';
            out += buf;
        }
        WaitForSingleObject(pi.hProcess, 15000);
        CloseHandle(pi.hProcess);
        CloseHandle(pi.hThread);
        if (!out.empty()) AppendLog(out);
    } else {
        CloseHandle(hWrite);
        AppendLog("[ERR] Failed to launch " + exe.string());
    }
    CloseHandle(hRead);
    if (reloadAfter) LoadChitFileToEditor(fileArg);
}

static std::string ReadOpenMWSharedState() {
    HANDLE hMap = OpenFileMappingA(FILE_MAP_READ, FALSE, "Local\\OpenMW_PluginState");
    if (!hMap) return "[DISCONNECTED] OpenMW is not running (or OpenMW_NativeLoader version.dll is not loaded).\r\nLaunch OpenMW with 'Build & Launch' to stream live C++20 & LuaJIT C-VM telemetry.";
    const char* ptr = (const char*)MapViewOfFile(hMap, FILE_MAP_READ, 0, 0, 8192);
    if (!ptr) { CloseHandle(hMap); return "[ERR] MapViewOfFile failed."; }
    std::string raw(ptr, strnlen(ptr, 8191));
    UnmapViewOfFile(ptr);
    CloseHandle(hMap);
    std::string out = "[CONNECTED] Live OpenMW Shared Memory (Local\\OpenMW_PluginState)\r\n==================================================================\r\n";
    for (char c : raw) {
        if (c == '\n') out += "\r\n";
        else if (c != '\r') out += c;
    }
    return out;
}

static void SendOpenMWPluginCmd(const std::string& channel, const std::string& payload = "1") {
    static uint32_t s_cmdSeq = 1;
    HANDLE hMap = OpenFileMappingA(FILE_MAP_WRITE, FALSE, "Local\\OpenMW_PluginCmd");
    if (!hMap) { AppendLog("[LIVE] OpenMW not running -- cannot send " + channel); return; }
    char* ptr = (char*)MapViewOfFile(hMap, FILE_MAP_WRITE, 0, 0, 4096);
    if (ptr) {
        std::string wire = std::to_string(s_cmdSeq++) + "|" + channel + "|" + payload;
        memset(ptr, 0, 4096);
        memcpy(ptr, wire.c_str(), std::min<size_t>(wire.size(), 4090));
        UnmapViewOfFile(ptr);
        AppendLog("[LIVE CMD] Sent '" + wire + "' to CSSE!");
    }
    CloseHandle(hMap);
}
static void RefreshCssePluginList() {
    if (!g_hPlgList) return;
    int sel = (int)SendMessageA(g_hPlgList, LB_GETCURSEL, 0, 0);
    SendMessageA(g_hPlgList, LB_RESETCONTENT, 0, 0);
    fs::path pDir = R"(C:\OpenMW 0.51.0\OpenMW_Plugins)", dDir = pDir / ".disabled";
    if (fs::exists(pDir)) for (const auto& e : fs::directory_iterator(pDir))
        if (e.is_regular_file() && e.path().extension() == ".dll")
            SendMessageA(g_hPlgList, LB_ADDSTRING, 0, (LPARAM)("[ACTIVE]   " + e.path().filename().string()).c_str());
    if (fs::exists(dDir)) for (const auto& e : fs::directory_iterator(dDir))
        if (e.is_regular_file() && e.path().extension() == ".dll")
            SendMessageA(g_hPlgList, LB_ADDSTRING, 0, (LPARAM)("[DISABLED] " + e.path().filename().string()).c_str());
    if (sel >= 0) SendMessageA(g_hPlgList, LB_SETCURSEL, sel, 0);
}
static void ToggleSelectedCssePlugin() {
    if (!g_hPlgList) return;
    int sel = (int)SendMessageA(g_hPlgList, LB_GETCURSEL, 0, 0);
    if (sel < 0) return;
    char buf[256]{}; SendMessageA(g_hPlgList, LB_GETTEXT, sel, (LPARAM)buf);
    std::string item(buf);
    fs::path pDir = R"(C:\OpenMW 0.51.0\OpenMW_Plugins)", dDir = pDir / ".disabled";
    fs::create_directories(dDir);
    std::error_code ec;
    if (item.rfind("[ACTIVE]", 0) == 0) {
        std::string dll = item.substr(11);
        fs::rename(pDir / dll, dDir / dll, ec);
        AppendLog(ec ? ("[CSSE] Cannot disable in-use DLL (exit OpenMW first): " + dll) : ("[CSSE] Disabled " + dll));
    } else if (item.rfind("[DISABLED]", 0) == 0) {
        std::string dll = item.substr(11);
        fs::rename(dDir / dll, pDir / dll, ec);
        if (!ec) { SendOpenMWPluginCmd("reload_all", "now"); AppendLog("[CSSE] Enabled & triggered hot-reload: " + dll); }
    }
    RefreshCssePluginList();
}

static std::string ReadOpenMWCfgSummary() {
    fs::path cfg = R"(C:\Morrowind Remastered\profiles\DEv\openmw.cfg)";
    if (!fs::exists(cfg)) return "[INFO] openmw.cfg not found at C:\\Morrowind Remastered\\profiles\\DEv\\openmw.cfg";
    std::ifstream f(cfg);
    std::string line, out = "[ACTIVE PROFILE] " + cfg.string() + "\r\n==================================================================\r\n";
    int nData = 0, nContent = 0;
    while (std::getline(f, line)) {
        if (!line.empty() && line.back() == '\r') line.pop_back();
        if (line.rfind("data=", 0) == 0) { nData++; out += "[DATA]    " + line.substr(5) + "\r\n"; }
        else if (line.rfind("content=", 0) == 0) { nContent++; out += "[CONTENT] " + line.substr(8) + "\r\n"; }
    }
    return "Data Paths: " + std::to_string(nData) + " | Active Content Plugins: " + std::to_string(nContent) + "\r\n" + out;
}

static std::string ReadOpenMWLogErrors() {
    char* up = nullptr; size_t len = 0;
    _dupenv_s(&up, &len, "USERPROFILE");
    fs::path logP = fs::path(up ? up : "C:\\Users\\s9045") / "OneDrive\\Documents\\My Games\\OpenMW\\openmw.log";
    if (up) free(up);
    if (!fs::exists(logP)) return "[INFO] openmw.log not found at " + logP.string();
    std::ifstream f(logP);
    std::string line, errs;
    int errCount = 0;
    while (std::getline(f, line)) {
        if (!line.empty() && line.back() == '\r') line.pop_back();
        if (line.find(" E]") != std::string::npos || line.find("Lua error") != std::string::npos || line.find("Warning:") != std::string::npos) {
            errCount++;
            errs += line + "\r\n";
        }
    }
    if (errs.empty()) errs = "[CLEAN] 0 errors or warnings in latest openmw.log!\r\n";
    return "[OPENMW.LOG] " + logP.string() + " | Errors/Warnings: " + std::to_string(errCount) + "\r\n==================================================================\r\n" + errs;
}

static void UpdateCursorStatus() {
    if (!g_hCode || !g_hStatus) return;
    CHARRANGE cr{};
    SendMessageA(g_hCode, EM_EXGETSEL, 0, (LPARAM)&cr);
    LRESULT ln = SendMessageA(g_hCode, EM_EXLINEFROMCHAR, 0, (LPARAM)cr.cpMin);
    LRESULT lineStart = SendMessageA(g_hCode, EM_LINEINDEX, (WPARAM)ln, 0);
    std::string st = "  Ln " + std::to_string((long)ln + 1) + ", Col " + std::to_string((long)(cr.cpMin - lineStart) + 1) + "   |   ChitLang v8.0.0 (Pure C++20)   |   Ctrl+S Save | Ctrl+F Find | Ctrl+L Lint | F5 Build & Launch";
    SetWindowTextA(g_hStatus, st.c_str());
}

static LRESULT CALLBACK CodeEditSubProc(HWND hWnd, UINT msg, WPARAM wParam, LPARAM lParam) {
    if (msg == WM_CHAR && wParam == '\t') {
        SendMessageA(hWnd, EM_REPLACESEL, TRUE, (LPARAM)"    ");
        UpdateCursorStatus();
        return 0;
    }
    if (msg == WM_CHAR && wParam == '\r') {
        CHARRANGE cr{};
        SendMessageA(hWnd, EM_EXGETSEL, 0, (LPARAM)&cr);
        LRESULT ln = SendMessageA(hWnd, EM_EXLINEFROMCHAR, 0, (LPARAM)cr.cpMin);
        char lineBuf[512]{};
        *(WORD*)lineBuf = sizeof(lineBuf) - 1;
        LRESULT len = SendMessageA(hWnd, EM_GETLINE, (WPARAM)ln, (LPARAM)lineBuf);
        lineBuf[len] = '\0';
        std::string cur(lineBuf);
        std::string indent = "\r\n";
        for (char c : cur) { if (c == ' ') indent += ' '; else break; }
        while (!cur.empty() && (cur.back() == ' ' || cur.back() == '\r' || cur.back() == '\n')) cur.pop_back();
        if (!cur.empty() && cur.back() == ':') indent += "    ";
        SendMessageA(hWnd, EM_REPLACESEL, TRUE, (LPARAM)indent.c_str());
        UpdateCursorStatus();
        return 0;
    }
    LRESULT r = CallWindowProcA(g_origCodeProc, hWnd, msg, wParam, lParam);
    if (msg == WM_KEYUP || msg == WM_LBUTTONUP) UpdateCursorStatus();
    return r;
}

static void OpenFindDialog() {
    if (!g_findMsg) g_findMsg = RegisterWindowMessageA(FINDMSGSTRINGA);
    ZeroMemory(&g_fr, sizeof(g_fr));
    g_fr.lStructSize = sizeof(g_fr);
    g_fr.hwndOwner = g_hWnd;
    g_fr.lpstrFindWhat = g_findBuf;
    g_fr.wFindWhatLen = sizeof(g_findBuf);
    g_fr.Flags = FR_DOWN;
    FindTextA(&g_fr);
}

static void LayoutControls(int w, int h) {
    MoveWindow(g_hTab, 8, 6, w - 16, 28, TRUE);
    int top = 42;
    MoveWindow(g_hPath, 10, top, w - 255, 24, TRUE);
    MoveWindow(g_hBtnNew,  w - 238, top, 72, 24, TRUE);
    MoveWindow(g_hBtnOpen, w - 162, top, 72, 24, TRUE);
    MoveWindow(g_hBtnSave, w - 86,  top, 76, 24, TRUE);

    int barH = 30;
    int logH = 145;
    int codeY = top + 30;
    int codeH = h - codeY - barH - logH - 18;
    if (codeH < 120) codeH = 120;
    MoveWindow(g_hCode, 10, codeY, w - 20, codeH, TRUE);

    int btnY = codeY + codeH + 6;
    MoveWindow(g_hBtnFmt,    10,  btnY, 92, 26, TRUE);
    MoveWindow(g_hBtnLint,   108, btnY, 92, 26, TRUE);
    MoveWindow(g_hBtnAudit,  206, btnY, 102, 26, TRUE);
    MoveWindow(g_hBtnEmit,   314, btnY, 96, 26, TRUE);
    MoveWindow(g_hBtnDoctor, 416, btnY, 104, 26, TRUE);
    MoveWindow(g_hBtnPack,    526,     btnY, 96, 26, TRUE);
    MoveWindow(g_hBtnAutofix, 628,     btnY, 108, 26, TRUE);
    MoveWindow(g_hBtnBuild,  w - 246, btnY, 110, 26, TRUE);
    MoveWindow(g_hBtnDev,    w - 130, btnY, 120, 26, TRUE);

    MoveWindow(g_hLog, 10, btnY + 32, w - 20, h - (btnY + 62), TRUE);
    int mgrW = 290;
    if (g_hLive) MoveWindow(g_hLive, 10, 42, w - mgrW - 26, h - 178, TRUE);
    if (g_hPlgList) MoveWindow(g_hPlgList, w - mgrW - 10, 42, mgrW, h - 214, TRUE);
    if (g_hBtnToggle) MoveWindow(g_hBtnToggle, w - mgrW - 10, h - 166, mgrW, 26, TRUE);
    if (g_hConIn) MoveWindow(g_hConIn, 10, h - 128, w - 190, 26, TRUE);
    if (g_hBtnCon) MoveWindow(g_hBtnCon, w - 174, h - 128, 164, 26, TRUE);
    if (g_hLuaInj) MoveWindow(g_hLuaInj, 10, h - 96, w - 190, 26, TRUE);
    if (g_hBtnInj) MoveWindow(g_hBtnInj, w - 174, h - 96, 164, 26, TRUE);
    if (g_hBtnReload) MoveWindow(g_hBtnReload, 10, h - 60, 180, 26, TRUE);
    if (g_hBtnPing) MoveWindow(g_hBtnPing, 198, h - 60, 180, 26, TRUE);
    if (g_hCfg) MoveWindow(g_hCfg, 10, 42, w - 20, h - 72, TRUE);
    if (g_hOmwLog) MoveWindow(g_hOmwLog, 10, 42, w - 20, h - 72, TRUE);
    if (g_hStatus) MoveWindow(g_hStatus, 0, h - 24, w, 24, TRUE);
}
static LRESULT CALLBACK WndProc(HWND hWnd, UINT msg, WPARAM wParam, LPARAM lParam) {
    switch (msg) {
        case WM_CREATE: {
            BOOL darkMode = TRUE;
            DwmSetWindowAttribute(hWnd, 20, &darkMode, sizeof(darkMode));

            g_hBgBrush   = CreateSolidBrush(RGB(13, 17, 23));
            g_hEditBrush = CreateSolidBrush(RGB(22, 27, 34));
            g_hUiFont    = CreateFontA(-14, 0, 0, 0, FW_NORMAL, FALSE, FALSE, FALSE, DEFAULT_CHARSET, 0, 0, CLEARTYPE_QUALITY, 0, "Segoe UI");
            g_hCodeFont  = CreateFontA(-15, 0, 0, 0, FW_NORMAL, FALSE, FALSE, FALSE, DEFAULT_CHARSET, 0, 0, CLEARTYPE_QUALITY, FIXED_PITCH, "Consolas");

            g_hTab = CreateWindowExA(0, WC_TABCONTROLA, "", WS_CHILD | WS_VISIBLE | WS_CLIPSIBLINGS, 0, 0, 0, 0, hWnd, (HMENU)IDC_TAB, nullptr, nullptr);
            TCITEMA tie{};
            tie.mask = TCIF_TEXT;
            tie.pszText = const_cast<char*>("ChitLang Studio -- Native C++20 IDE");
            TabCtrl_InsertItem(g_hTab, 0, &tie);
            tie.pszText = const_cast<char*>("Live OpenMW C-VM Telemetry");
            TabCtrl_InsertItem(g_hTab, 1, &tie);
            tie.pszText = const_cast<char*>("Load Order & CFG");
            TabCtrl_InsertItem(g_hTab, 2, &tie);
            tie.pszText = const_cast<char*>("openmw.log Inspector");
            TabCtrl_InsertItem(g_hTab, 3, &tie);

            g_hPath = CreateWindowExA(WS_EX_CLIENTEDGE, "EDIT", "", WS_CHILD | WS_VISIBLE | ES_AUTOHSCROLL, 0, 0, 0, 0, hWnd, (HMENU)IDC_PATH_EDIT, nullptr, nullptr);
            g_hBtnNew  = CreateWindowExA(0, "BUTTON", "New...", WS_CHILD | WS_VISIBLE | BS_OWNERDRAW, 0, 0, 0, 0, hWnd, (HMENU)IDC_BTN_NEW, nullptr, nullptr);
            g_hBtnOpen = CreateWindowExA(0, "BUTTON", "Open...", WS_CHILD | WS_VISIBLE | BS_OWNERDRAW, 0, 0, 0, 0, hWnd, (HMENU)IDC_BTN_OPEN, nullptr, nullptr);
            g_hBtnSave = CreateWindowExA(0, "BUTTON", "Save", WS_CHILD | WS_VISIBLE | BS_OWNERDRAW, 0, 0, 0, 0, hWnd, (HMENU)IDC_BTN_SAVE, nullptr, nullptr);

            g_hCode = CreateWindowExA(WS_EX_CLIENTEDGE, "RICHEDIT50W", "", WS_CHILD | WS_VISIBLE | WS_VSCROLL | WS_HSCROLL | ES_MULTILINE | ES_AUTOVSCROLL | ES_AUTOHSCROLL | ES_WANTRETURN, 0, 0, 0, 0, hWnd, (HMENU)IDC_CODE_EDIT, nullptr, nullptr);
            SendMessageA(g_hCode, EM_SETBKGNDCOLOR, 0, (LPARAM)RGB(22, 27, 34));
            SendMessageA(g_hCode, EM_SETEVENTMASK, 0, ENM_CHANGE);

            g_hLog = CreateWindowExA(WS_EX_CLIENTEDGE, "EDIT", "", WS_CHILD | WS_VISIBLE | WS_VSCROLL | ES_MULTILINE | ES_AUTOVSCROLL | ES_READONLY, 0, 0, 0, 0, hWnd, (HMENU)IDC_LOG_EDIT, nullptr, nullptr);

            g_hBtnFmt    = CreateWindowExA(0, "BUTTON", "Format (fmt)", WS_CHILD | WS_VISIBLE | BS_OWNERDRAW, 0, 0, 0, 0, hWnd, (HMENU)IDC_BTN_FMT, nullptr, nullptr);
            g_hBtnLint   = CreateWindowExA(0, "BUTTON", "Lint (lint)", WS_CHILD | WS_VISIBLE | BS_OWNERDRAW, 0, 0, 0, 0, hWnd, (HMENU)IDC_BTN_LINT, nullptr, nullptr);
            g_hBtnAudit  = CreateWindowExA(0, "BUTTON", "Audit 100/100", WS_CHILD | WS_VISIBLE | BS_OWNERDRAW, 0, 0, 0, 0, hWnd, (HMENU)IDC_BTN_AUDIT, nullptr, nullptr);
            g_hBtnEmit   = CreateWindowExA(0, "BUTTON", "Emit Lua", WS_CHILD | WS_VISIBLE | BS_OWNERDRAW, 0, 0, 0, 0, hWnd, (HMENU)IDC_BTN_EMIT, nullptr, nullptr);
            g_hBtnDoctor = CreateWindowExA(0, "BUTTON", "Modlist Health", WS_CHILD | WS_VISIBLE | BS_OWNERDRAW, 0, 0, 0, 0, hWnd, (HMENU)IDC_BTN_DOCTOR, nullptr, nullptr);
            g_hBtnPack    = CreateWindowExA(0, "BUTTON", "Package ZIP", WS_CHILD | WS_VISIBLE | BS_OWNERDRAW, 0, 0, 0, 0, hWnd, (HMENU)IDC_BTN_PACK, nullptr, nullptr);
            g_hBtnAutofix = CreateWindowExA(0, "BUTTON", "Engine AutoFix", WS_CHILD | WS_VISIBLE | BS_OWNERDRAW, 0, 0, 0, 0, hWnd, (HMENU)IDC_BTN_AUTOFIX, nullptr, nullptr);
            SendMessageA(g_hBtnAutofix, WM_SETFONT, (WPARAM)g_hUiFont, TRUE);
            g_hCfg       = CreateWindowExA(WS_EX_CLIENTEDGE, "EDIT", "", WS_CHILD | WS_VSCROLL | ES_MULTILINE | ES_AUTOVSCROLL | ES_READONLY, 0, 0, 0, 0, hWnd, (HMENU)IDC_CFG_EDIT, nullptr, nullptr);
            g_hOmwLog    = CreateWindowExA(WS_EX_CLIENTEDGE, "EDIT", "", WS_CHILD | WS_VSCROLL | ES_MULTILINE | ES_AUTOVSCROLL | ES_READONLY, 0, 0, 0, 0, hWnd, (HMENU)IDC_OMWLOG_EDIT, nullptr, nullptr);
            g_hStatus    = CreateWindowExA(0, "STATIC", "  ChitScript v8.0.0 Ready", WS_CHILD | WS_VISIBLE | SS_CENTERIMAGE, 0, 0, 0, 0, hWnd, (HMENU)IDC_STATUS_BAR, nullptr, nullptr);
            g_origCodeProc = (WNDPROC)SetWindowLongPtrA(g_hCode, GWLP_WNDPROC, (LONG_PTR)CodeEditSubProc);
            SendMessageA(g_hBtnPack, WM_SETFONT, (WPARAM)g_hUiFont, TRUE);
            SendMessageA(g_hCfg, WM_SETFONT, (WPARAM)g_hCodeFont, TRUE);
            SendMessageA(g_hOmwLog, WM_SETFONT, (WPARAM)g_hCodeFont, TRUE);
            SendMessageA(g_hStatus, WM_SETFONT, (WPARAM)g_hUiFont, TRUE);
            g_hLive      = CreateWindowExA(WS_EX_CLIENTEDGE, "EDIT", "", WS_CHILD | WS_VSCROLL | ES_MULTILINE | ES_AUTOVSCROLL | ES_READONLY, 0, 0, 0, 0, hWnd, (HMENU)IDC_LIVE_EDIT, nullptr, nullptr);
            g_hLuaInj    = CreateWindowExA(WS_EX_CLIENTEDGE, "EDIT", "ui.showMessage('Hello from ChitScript C++20!')", WS_CHILD | ES_AUTOHSCROLL, 0, 0, 0, 0, hWnd, (HMENU)IDC_LUA_INJECT, nullptr, nullptr);
            g_hBtnInj    = CreateWindowExA(0, "BUTTON", "Run Lua in OpenMW", WS_CHILD, 0, 0, 0, 0, hWnd, (HMENU)IDC_BTN_INJECT, nullptr, nullptr);
            g_hBtnReload = CreateWindowExA(0, "BUTTON", "Hot-Reload Native DLLs", WS_CHILD, 0, 0, 0, 0, hWnd, (HMENU)IDC_BTN_RELOAD, nullptr, nullptr);
            g_hPlgList   = CreateWindowExA(WS_EX_CLIENTEDGE, "LISTBOX", "", WS_CHILD | WS_VSCROLL | LBS_NOTIFY, 0, 0, 0, 0, hWnd, (HMENU)IDC_PLG_LIST, nullptr, nullptr);
            g_hBtnToggle = CreateWindowExA(0, "BUTTON", "Toggle Selected CSSE DLL", WS_CHILD, 0, 0, 0, 0, hWnd, (HMENU)IDC_BTN_TOGGLE, nullptr, nullptr);
            g_hBtnPing   = CreateWindowExA(0, "BUTTON", "Ping Custom C++ Plugin", WS_CHILD, 0, 0, 0, 0, hWnd, (HMENU)IDC_BTN_PING, nullptr, nullptr);
            g_hConIn     = CreateWindowExA(WS_EX_CLIENTEDGE, "EDIT", "csse_ver", WS_CHILD | ES_AUTOHSCROLL, 0, 0, 0, 0, hWnd, (HMENU)IDC_CON_INPUT, nullptr, nullptr);
            g_hBtnCon    = CreateWindowExA(0, "BUTTON", "Run CSSE Console (~)", WS_CHILD, 0, 0, 0, 0, hWnd, (HMENU)IDC_BTN_CONSOLE, nullptr, nullptr);
            SendMessageA(g_hLuaInj, WM_SETFONT, (WPARAM)g_hCodeFont, TRUE);
            SendMessageA(g_hBtnInj, WM_SETFONT, (WPARAM)g_hUiFont, TRUE);
            SendMessageA(g_hLive, WM_SETFONT, (WPARAM)g_hCodeFont, TRUE);
            SendMessageA(g_hBtnReload, WM_SETFONT, (WPARAM)g_hUiFont, TRUE);
            SendMessageA(g_hPlgList, WM_SETFONT, (WPARAM)g_hCodeFont, TRUE);
            SendMessageA(g_hBtnToggle, WM_SETFONT, (WPARAM)g_hUiFont, TRUE);
            SendMessageA(g_hBtnPing, WM_SETFONT, (WPARAM)g_hUiFont, TRUE);
            SendMessageA(g_hConIn, WM_SETFONT, (WPARAM)g_hCodeFont, TRUE);
            SendMessageA(g_hBtnCon, WM_SETFONT, (WPARAM)g_hUiFont, TRUE);
            SetTimer(hWnd, 1, 1000, nullptr);
            g_hBtnBuild  = CreateWindowExA(0, "BUTTON", "Compile Mod", WS_CHILD | WS_VISIBLE | BS_OWNERDRAW, 0, 0, 0, 0, hWnd, (HMENU)IDC_BTN_BUILD, nullptr, nullptr);
            g_hBtnDev    = CreateWindowExA(0, "BUTTON", "Build & Launch", WS_CHILD | WS_VISIBLE | BS_OWNERDRAW, 0, 0, 0, 0, hWnd, (HMENU)IDC_BTN_DEV, nullptr, nullptr);

            for (HWND ctl : { g_hTab, g_hPath, g_hBtnNew, g_hBtnOpen, g_hBtnSave, g_hBtnFmt, g_hBtnLint, g_hBtnAudit, g_hBtnEmit, g_hBtnDoctor, g_hBtnBuild, g_hBtnDev }) {
                SendMessageA(ctl, WM_SETFONT, (WPARAM)g_hUiFont, TRUE);
            }
            SendMessageA(g_hCode, WM_SETFONT, (WPARAM)g_hCodeFont, TRUE);
            SendMessageA(g_hLog,  WM_SETFONT, (WPARAM)g_hCodeFont, TRUE);

            AppendLog("ChitLang Studio v8.0.0 -- Native C++20 OpenMW Compiler & IDE");
            if (fs::exists("examples_kinetic_feel.chit")) LoadChitFileToEditor("examples_kinetic_feel.chit");
            else if (fs::exists("examples\\examples_kinetic_feel.chit")) LoadChitFileToEditor("examples\\examples_kinetic_feel.chit");
            return 0;
        }
        case WM_DRAWITEM: DrawModernButton(reinterpret_cast<const DRAWITEMSTRUCT*>(lParam)); return TRUE; case WM_CTLCOLOREDIT:
        case WM_CTLCOLORSTATIC: {
            HDC hdc = (HDC)wParam;
            HWND hCtl = (HWND)lParam;
            if (hCtl == g_hLog) {
                SetTextColor(hdc, RGB(126, 231, 135));
                SetBkColor(hdc, RGB(13, 17, 23));
                return (LRESULT)g_hBgBrush;
            }
            SetTextColor(hdc, RGB(230, 237, 243));
            SetBkColor(hdc, RGB(22, 27, 34));
            return (LRESULT)g_hEditBrush;
        }
        case WM_TIMER:
            if (wParam == 1 && g_activeTab == 1 && g_hLive) {
                SetWindowTextA(g_hLive, ReadOpenMWSharedState().c_str());
            }
            return 0;
        case WM_NOTIFY: {
            LPNMHDR nm = (LPNMHDR)lParam;
            if (nm && nm->idFrom == IDC_TAB && nm->code == TCN_SELCHANGE) {
                g_activeTab = TabCtrl_GetCurSel(g_hTab);
                int showEd = (g_activeTab == 0) ? SW_SHOW : SW_HIDE;
                int showLv = (g_activeTab == 1) ? SW_SHOW : SW_HIDE;
                for (HWND c : { g_hPath, g_hBtnNew, g_hBtnOpen, g_hBtnSave, g_hCode, g_hLog, g_hBtnFmt, g_hBtnLint, g_hBtnAudit, g_hBtnEmit, g_hBtnDoctor, g_hBtnPack, g_hBtnAutofix, g_hBtnBuild, g_hBtnDev }) {
                    ShowWindow(c, showEd);
                }
                for (HWND c : { g_hLive, g_hLuaInj, g_hBtnInj, g_hBtnReload, g_hPlgList, g_hBtnToggle, g_hBtnPing, g_hConIn, g_hBtnCon }) ShowWindow(c, showLv);
                ShowWindow(g_hCfg, (g_activeTab == 2) ? SW_SHOW : SW_HIDE);
                ShowWindow(g_hOmwLog, (g_activeTab == 3) ? SW_SHOW : SW_HIDE);
                if (g_activeTab == 1) { RefreshCssePluginList(); SetWindowTextA(g_hLive, ReadOpenMWSharedState().c_str()); }
                if (g_activeTab == 2) SetWindowTextA(g_hCfg, ReadOpenMWCfgSummary().c_str());
                if (g_activeTab == 3) SetWindowTextA(g_hOmwLog, ReadOpenMWLogErrors().c_str());
            }
            return 0;
        }
        case WM_SIZE:
            LayoutControls(LOWORD(lParam), HIWORD(lParam));
            return 0;
        case WM_COMMAND: {
            int id = LOWORD(wParam);
            int code = HIWORD(wParam);
            if (id == IDC_CODE_EDIT && code == EN_CHANGE) {
                HighlightChitSyntax();
                return 0;
            }
            if (id == IDC_BTN_SAVE) SaveEditorToFile();
            else if (id == IDC_BTN_FMT) RunChitCommand("fmt", true);
            else if (id == IDC_BTN_LINT) RunChitCommand("lint");
            else if (id == IDC_BTN_AUDIT) RunChitCommand("audit");
            else if (id == IDC_BTN_EMIT) RunChitCommand("emit");
            else if (id == IDC_BTN_DOCTOR) ShowModlistHealthWizard(hWnd);
            else if (id == IDC_BTN_PACK) RunChitCommand("pack");
            else if (id == IDC_BTN_AUTOFIX) RunChitCommand("autofix");
            else if (id == IDC_BTN_RELOAD) { SendOpenMWPluginCmd("reload_all", "now"); RefreshCssePluginList(); }
            else if (id == IDC_BTN_TOGGLE) ToggleSelectedCssePlugin();
            else if (id == IDC_BTN_PING) { SendOpenMWPluginCmd("custom_ping", "studio_ping"); SetWindowTextA(g_hLive, ReadOpenMWSharedState().c_str()); }
            else if (id == IDC_BTN_CONSOLE) { std::string cmdLine = GetWinText(g_hConIn); if (!cmdLine.empty()) { SendOpenMWPluginCmd("csse_console", cmdLine); Sleep(60); SetWindowTextA(g_hLive, ReadOpenMWSharedState().c_str()); } }
            else if (id == IDC_BTN_INJECT) { std::string snip = GetWinText(g_hLuaInj); if (!snip.empty()) { SendOpenMWPluginCmd("EvalLua", snip); SetWindowTextA(g_hLive, ReadOpenMWSharedState().c_str()); } }
            else if (id == IDC_BTN_BUILD) RunChitCommand("build");
            else if (id == IDC_BTN_DEV) RunChitCommand("dev");
            else if (id == IDC_BTN_OPEN || id == IDC_BTN_NEW) {
                char fileBuf[MAX_PATH]{};
                OPENFILENAMEA ofn{};
                ofn.lStructSize = sizeof(ofn);
                ofn.hwndOwner = hWnd;
                ofn.lpstrFilter = "ChitLang Script (*.chit)\0*.chit\0All Files (*.*)\0*.*\0";
                ofn.lpstrFile = fileBuf;
                ofn.nMaxFile = MAX_PATH;
                ofn.lpstrDefExt = "chit";
                if (id == IDC_BTN_OPEN) {
                    ofn.Flags = OFN_FILEMUSTEXIST | OFN_PATHMUSTEXIST;
                    if (GetOpenFileNameA(&ofn)) LoadChitFileToEditor(fileBuf);
                } else {
                    ofn.Flags = OFN_OVERWRITEPROMPT;
                    if (GetSaveFileNameA(&ofn)) {
                        fs::path np(fileBuf);
                        std::string modN = np.stem().string();
                        std::string tpl = "mod \"" + modN + "\" version \"1.0.0\"\n"
                                          "import math, entity, combat, world, native, ui\n\n"
                                          "on key(\"G\"):\n"
                                          "    say \"" + modN + " active @ {native.fps()} FPS!\"\n";
                        std::ofstream f(np, std::ios::binary);
                        f << tpl;
                        f.close();
                        LoadChitFileToEditor(np);
                    }
                }
            }
            return 0;
        }
        case WM_DESTROY:
            if (g_hUiFont) DeleteObject(g_hUiFont);
            if (g_hCodeFont) DeleteObject(g_hCodeFont);
            if (g_hBgBrush) DeleteObject(g_hBgBrush);
            if (g_hEditBrush) DeleteObject(g_hEditBrush);
            PostQuitMessage(0);
            return 0;
    }
    if (g_findMsg && msg == g_findMsg) {
        LPFINDREPLACEA lpfr = (LPFINDREPLACEA)lParam;
        if (lpfr && (lpfr->Flags & FR_FINDNEXT)) {
            CHARRANGE cr{}; SendMessageA(g_hCode, EM_EXGETSEL, 0, (LPARAM)&cr);
            FINDTEXTEXA ft{}; ft.chrg.cpMin = cr.cpMax; ft.chrg.cpMax = -1; ft.lpstrText = lpfr->lpstrFindWhat;
            if (SendMessageA(g_hCode, EM_FINDTEXTEX, FR_DOWN, (LPARAM)&ft) != -1) {
                SendMessageA(g_hCode, EM_EXSETSEL, 0, (LPARAM)&ft.chrgText);
                SetFocus(g_hCode);
            }
        }
        return 0;
    }
    return DefWindowProcA(hWnd, msg, wParam, lParam);
}

int WINAPI WinMain(HINSTANCE hInst, HINSTANCE, LPSTR, int nCmdShow) {
    LoadLibraryA("msftedit.dll");
    INITCOMMONCONTROLSEX icex{ sizeof(icex), ICC_TAB_CLASSES };
    InitCommonControlsEx(&icex);

    WNDCLASSEXA wc{};
    wc.cbSize = sizeof(wc);
    wc.lpfnWndProc = WndProc;
    wc.hInstance = hInst;
    wc.hIcon = LoadIconA(hInst, MAKEINTRESOURCEA(1));
    wc.hCursor = LoadCursorA(nullptr, IDC_ARROW);
    wc.hbrBackground = CreateSolidBrush(RGB(13, 17, 23));
    wc.lpszClassName = "ChitScriptNativeGuiClass";
    RegisterClassExA(&wc);

    g_hWnd = CreateWindowExA(0, wc.lpszClassName, "ChitScript v8.0.0 -- Native C++20 OpenMW Studio (Dark IDE)",
        WS_OVERLAPPEDWINDOW, CW_USEDEFAULT, CW_USEDEFAULT, 1040, 740, nullptr, nullptr, hInst, nullptr);
    ShowWindow(g_hWnd, nCmdShow);
    UpdateWindow(g_hWnd);

    MSG msg{};
    while (GetMessageA(&msg, nullptr, 0, 0)) {
        if (msg.message == WM_KEYDOWN && (GetKeyState(VK_CONTROL) & 0x8000)) {
            if (msg.wParam == 'S') { SaveEditorToFile(); continue; }
            if (msg.wParam == 'L') { RunChitCommand("lint"); continue; }
            if (msg.wParam == 'F') { OpenFindDialog(); continue; }
        } else if (msg.message == WM_KEYDOWN && msg.wParam == VK_F5) {
            RunChitCommand("dev");
            continue;
        }
        TranslateMessage(&msg);
        DispatchMessageA(&msg);
    }
    return (int)msg.wParam;
}




