#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#include <wchar.h>

int WINAPI wWinMain(HINSTANCE instance, HINSTANCE unused, PWSTR command, int show) {
    WCHAR root[32768], dll[32768], entry[32768];
    DWORD n = GetModuleFileNameW(NULL, root, 32768);
    if (!n || n > 32600) return 1;
    // The handle lives as long as any Realm window and its managed desktop session.
    HANDLE running = CreateMutexW(NULL, FALSE, L"Local\\Realm.Native.Codex.Running");
    *wcsrchr(root, L'\\') = 0;
    swprintf(dll, 32768, L"%ls\\python312.dll", root);
    swprintf(entry, 32768, L"%ls\\realm.py", root);
    SetDefaultDllDirectories(LOAD_LIBRARY_SEARCH_DEFAULT_DIRS);
    HMODULE python = LoadLibraryW(dll);
    int (*run)(int, wchar_t **) = python ? (void *) GetProcAddress(python, "Py_Main") : NULL;
    wchar_t *args[] = {dll, L"-I", L"-B", entry, NULL};
    int result = run ? run(4, args) : 1;
    if (running) CloseHandle(running);
    if (result) MessageBoxW(NULL, L"Realm could not start. Reinstall the complete Windows package.", L"Realm", MB_ICONERROR);
    return result;
}
