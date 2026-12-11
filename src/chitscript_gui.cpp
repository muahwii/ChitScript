#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#include <commctrl.h>
#include <commdlg.h>
#include <string>
#include <vector>
#include <fstream>
#include <sstream>
#include <filesystem>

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

static HWND g_hWnd = nullptr, g_hTab = nullptr, g_hPath = nullptr, g_hCode = nullptr, g_hLog = nullptr;
static HWND g_hBtnNew = nullptr, g_hBtnOpen = nullptr, g_hBtnSave = nullptr;
static HWND g_hBtnFmt = nullptr, g_hBtnLint = nullptr, g_hBtnAudit = nullptr, g_hBtnEmit = nullptr;
static HWND g_hBtnBuild = nullptr, g_hBtnDev = nullptr, g_hBtnDoctor = nullptr;
static HFONT g_hUiFont = nullptr, g_hCodeFont = nullptr;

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
static void RunChitCommand(const std::string& subcmd, bool reloadAfter = false) {
    if (subcmd != "doctor" && !SaveEditorToFile()) return;
    fs::path exe = ResolveChitExe();
    std::string fileArg = GetWinText(g_hPath);
    std::string cmd = "\"" + exe.string() + "\" " + subcmd;
    if (subcmd != "doctor") cmd += " \"" + fileArg + "\"";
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

static void LayoutControls(int w, int h) {
    MoveWindow(g_hTab, 8, 6, w - 16, 28, TRUE);
    int top = 42;
    MoveWindow(g_hPath, 10, top, w - 255, 24, TRUE);
    MoveWindow(g_hBtnNew,  w - 238, top, 72, 24, TRUE);
    MoveWindow(g_hBtnOpen, w - 162, top, 72, 24, TRUE);
    MoveWindow(g_hBtnSave, w - 86,  top, 76, 24, TRUE);

    int barH = 30;
    int logH = 140;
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
    MoveWindow(g_hBtnBuild,  w - 246, btnY, 110, 26, TRUE);
    MoveWindow(g_hBtnDev,    w - 130, btnY, 120, 26, TRUE);

    MoveWindow(g_hLog, 10, btnY + 32, w - 20, h - (btnY + 38), TRUE);
}

static LRESULT CALLBACK WndProc(HWND hWnd, UINT msg, WPARAM wParam, LPARAM lParam) {
    switch (msg) {
        case WM_CREATE: {
            g_hUiFont = CreateFontA(-14, 0, 0, 0, FW_NORMAL, FALSE, FALSE, FALSE, DEFAULT_CHARSET, 0, 0, CLEARTYPE_QUALITY, 0, "Segoe UI");
            g_hCodeFont = CreateFontA(-15, 0, 0, 0, FW_NORMAL, FALSE, FALSE, FALSE, DEFAULT_CHARSET, 0, 0, CLEARTYPE_QUALITY, FIXED_PITCH, "Consolas");

            g_hTab = CreateWindowExA(0, WC_TABCONTROLA, "", WS_CHILD | WS_VISIBLE | WS_CLIPSIBLINGS, 0, 0, 0, 0, hWnd, (HMENU)IDC_TAB, nullptr, nullptr);
            TCITEMA tie{};
            tie.mask = TCIF_TEXT;
            tie.pszText = const_cast<char*>("ChitLang C++20 Studio (Zero Python)");
            TabCtrl_InsertItem(g_hTab, 0, &tie);

            g_hPath = CreateWindowExA(WS_EX_CLIENTEDGE, "EDIT", "", WS_CHILD | WS_VISIBLE | ES_AUTOHSCROLL, 0, 0, 0, 0, hWnd, (HMENU)IDC_PATH_EDIT, nullptr, nullptr);
            g_hBtnNew  = CreateWindowExA(0, "BUTTON", "New...",  WS_CHILD | WS_VISIBLE, 0, 0, 0, 0, hWnd, (HMENU)IDC_BTN_NEW, nullptr, nullptr);
            g_hBtnOpen = CreateWindowExA(0, "BUTTON", "Open...", WS_CHILD | WS_VISIBLE, 0, 0, 0, 0, hWnd, (HMENU)IDC_BTN_OPEN, nullptr, nullptr);
            g_hBtnSave = CreateWindowExA(0, "BUTTON", "Save",    WS_CHILD | WS_VISIBLE, 0, 0, 0, 0, hWnd, (HMENU)IDC_BTN_SAVE, nullptr, nullptr);

            g_hCode = CreateWindowExA(WS_EX_CLIENTEDGE, "EDIT", "", WS_CHILD | WS_VISIBLE | WS_VSCROLL | WS_HSCROLL | ES_MULTILINE | ES_AUTOVSCROLL | ES_AUTOHSCROLL | ES_WANTRETURN, 0, 0, 0, 0, hWnd, (HMENU)IDC_CODE_EDIT, nullptr, nullptr);
            g_hLog  = CreateWindowExA(WS_EX_CLIENTEDGE, "EDIT", "", WS_CHILD | WS_VISIBLE | WS_VSCROLL | ES_MULTILINE | ES_AUTOVSCROLL | ES_READONLY, 0, 0, 0, 0, hWnd, (HMENU)IDC_LOG_EDIT, nullptr, nullptr);

            g_hBtnFmt    = CreateWindowExA(0, "BUTTON", "Format (fmt)",   WS_CHILD | WS_VISIBLE, 0, 0, 0, 0, hWnd, (HMENU)IDC_BTN_FMT, nullptr, nullptr);
            g_hBtnLint   = CreateWindowExA(0, "BUTTON", "Lint (lint)",    WS_CHILD | WS_VISIBLE, 0, 0, 0, 0, hWnd, (HMENU)IDC_BTN_LINT, nullptr, nullptr);
            g_hBtnAudit  = CreateWindowExA(0, "BUTTON", "Audit 100/100",  WS_CHILD | WS_VISIBLE, 0, 0, 0, 0, hWnd, (HMENU)IDC_BTN_AUDIT, nullptr, nullptr);
            g_hBtnEmit   = CreateWindowExA(0, "BUTTON", "Emit Lua",       WS_CHILD | WS_VISIBLE, 0, 0, 0, 0, hWnd, (HMENU)IDC_BTN_EMIT, nullptr, nullptr);
            g_hBtnDoctor = CreateWindowExA(0, "BUTTON", "Doctor CFG",     WS_CHILD | WS_VISIBLE, 0, 0, 0, 0, hWnd, (HMENU)IDC_BTN_DOCTOR, nullptr, nullptr);
            g_hBtnBuild  = CreateWindowExA(0, "BUTTON", "Compile Mod",    WS_CHILD | WS_VISIBLE, 0, 0, 0, 0, hWnd, (HMENU)IDC_BTN_BUILD, nullptr, nullptr);
            g_hBtnDev    = CreateWindowExA(0, "BUTTON", "Build & Launch", WS_CHILD | WS_VISIBLE, 0, 0, 0, 0, hWnd, (HMENU)IDC_BTN_DEV, nullptr, nullptr);

            for (HWND ctl : { g_hTab, g_hPath, g_hBtnNew, g_hBtnOpen, g_hBtnSave, g_hBtnFmt, g_hBtnLint, g_hBtnAudit, g_hBtnEmit, g_hBtnDoctor, g_hBtnBuild, g_hBtnDev }) {
                SendMessageA(ctl, WM_SETFONT, (WPARAM)g_hUiFont, TRUE);
            }
            SendMessageA(g_hCode, WM_SETFONT, (WPARAM)g_hCodeFont, TRUE);
            SendMessageA(g_hLog,  WM_SETFONT, (WPARAM)g_hCodeFont, TRUE);

            AppendLog("ChitScript Native C++20 Studio v2.11.0 (100% Pure C++20 -- Zero Python)");
            if (fs::exists("examples_kinetic_feel.chit")) LoadChitFileToEditor("examples_kinetic_feel.chit");
            else if (fs::exists("examples\\examples_kinetic_feel.chit")) LoadChitFileToEditor("examples\\examples_kinetic_feel.chit");
            return 0;
        }
        case WM_SIZE:
            LayoutControls(LOWORD(lParam), HIWORD(lParam));
            return 0;
        case WM_COMMAND: {
            int id = LOWORD(wParam);
            if (id == IDC_BTN_SAVE) SaveEditorToFile();
            else if (id == IDC_BTN_FMT) RunChitCommand("fmt", true);
            else if (id == IDC_BTN_LINT) RunChitCommand("lint");
            else if (id == IDC_BTN_AUDIT) RunChitCommand("audit");
            else if (id == IDC_BTN_EMIT) RunChitCommand("emit");
            else if (id == IDC_BTN_DOCTOR) RunChitCommand("doctor");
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
            PostQuitMessage(0);
            return 0;
    }
    return DefWindowProcA(hWnd, msg, wParam, lParam);
}

int WINAPI WinMain(HINSTANCE hInst, HINSTANCE, LPSTR, int nCmdShow) {
    INITCOMMONCONTROLSEX icex{ sizeof(icex), ICC_TAB_CLASSES };
    InitCommonControlsEx(&icex);

    WNDCLASSEXA wc{};
    wc.cbSize = sizeof(wc);
    wc.lpfnWndProc = WndProc;
    wc.hInstance = hInst;
    wc.hCursor = LoadCursorA(nullptr, IDC_ARROW);
    wc.hbrBackground = (HBRUSH)(COLOR_WINDOW + 1);
    wc.lpszClassName = "ChitScriptNativeGuiClass";
    RegisterClassExA(&wc);

    g_hWnd = CreateWindowExA(0, wc.lpszClassName, "ChitScript v2.11.0 -- Native C++20 OpenMW Studio (Zero Python)",
        WS_OVERLAPPEDWINDOW, CW_USEDEFAULT, CW_USEDEFAULT, 1020, 720, nullptr, nullptr, hInst, nullptr);
    ShowWindow(g_hWnd, nCmdShow);
    UpdateWindow(g_hWnd);

    MSG msg{};
    while (GetMessageA(&msg, nullptr, 0, 0)) {
        TranslateMessage(&msg);
        DispatchMessageA(&msg);
    }
    return (int)msg.wParam;
}