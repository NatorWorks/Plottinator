/* Startet Plottinator mit dem mitgelieferten Python, ohne Konsolenfenster. */
#ifndef UNICODE
#define UNICODE
#endif
#include <windows.h>
#include <stdlib.h>
#include <wchar.h>
typedef int (*Main)(int, wchar_t **);
int WINAPI wWinMain(HINSTANCE a, HINSTANCE b, LPWSTR c, int d) {
    static wchar_t dir[32768], dll[32800];
    const wchar_t *weg[] = {L"PYTHONHOME", L"PYTHONPATH", L"PYTHONSTARTUP", L"QT_PLUGIN_PATH", L"QT_QPA_PLATFORM_PLUGIN_PATH", L"QT_STYLE_OVERRIDE", 0};
    for (int i = 0; weg[i]; i++) SetEnvironmentVariableW(weg[i], NULL);
    GetModuleFileNameW(NULL, dir, 32767);
    wchar_t *s = wcsrchr(dir, L'\\'); if (s) *s = 0;
    wcscpy(dll, dir); wcscat(dll, L"\\python312.dll");
    HMODULE m = LoadLibraryExW(dll, NULL, LOAD_WITH_ALTERED_SEARCH_PATH);
    Main f = m ? (Main)(void *)GetProcAddress(m, "Py_Main") : NULL;
    if (!f) { MessageBoxW(NULL, L"Plottinator ist unvollst\u00e4ndig installiert. Bitte neu installieren.\n\nPlottinator is not installed completely. Please reinstall.", L"Plottinator", MB_ICONERROR); return 1; }
    if (s) *s = L'\\';
    wchar_t **v = calloc(__argc + 6, sizeof *v);
    int n = 0; v[n++] = dir; v[n++] = L"-P"; v[n++] = L"-s"; v[n++] = L"-m"; v[n++] = L"plottinator";
    for (int i = 1; i < __argc; i++) v[n++] = __wargv[i];
    int r = f(n, v);
    if (r) MessageBoxW(NULL, L"Plottinator wurde unerwartet beendet. Einzelheiten stehen in:\nPlottinator ended unexpectedly. Details are in:\n\n%LOCALAPPDATA%\\plottinator\\start.log", L"Plottinator", MB_ICONERROR);
    return r;
}
