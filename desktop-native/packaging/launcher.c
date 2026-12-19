#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#include <wchar.h>

int WINAPI wWinMain(HINSTANCE instance, HINSTANCE unused, PWSTR command, int show) {
    WCHAR root[32768], dll[32768], entry[32768];
    DWORD n = GetModuleFileNameW(NULL, root, 32768);
    if (!n || n > 32600) return 1;
    // The handle lives as long as any Realm window and its managed desktop session.
    HANDLE running = CreateMutexW(NULL, FALSE, L"Local\\Realm.Native.Codex.Running");
    if (!running) return 1;
    // Setup holds this mutex while swapping Current. Never load a partial runtime.
    HANDLE setup = OpenMutexW(SYNCHRONIZE, FALSE, L"Local\\Realm.Native.Codex.Setup");
    if (setup) {
        CloseHandle(setup);
        CloseHandle(running);
        MessageBoxW(NULL, L"Realm Setup is running. Open Realm after setup finishes.", L"Realm", MB_ICONINFORMATION);
        return 32;
    }
    wchar_t *separator = wcsrchr(root, L'\\');
    if (!separator) return 1;
    *separator = 0;
    swprintf(dll, 32768, L"%ls\\python312.dll", root);
    swprintf(entry, 32768, L"%ls\\windows-entry.py", root);
    *separator = L'\\';
    if (!SetDefaultDllDirectories(LOAD_LIBRARY_SEARCH_DEFAULT_DIRS)) return 1;
    // A different Qt installation can export incompatible plugins globally.
    SetEnvironmentVariableW(L"QT_PLUGIN_PATH", NULL);
    SetEnvironmentVariableW(L"QT_QPA_PLATFORM_PLUGIN_PATH", NULL);
    SetEnvironmentVariableW(L"QT_QPA_PLATFORM", NULL);
    HMODULE python = LoadLibraryW(dll);
    int (*run)(int, wchar_t **) = python ? (void *) GetProcAddress(python, "Py_Main") : NULL;
    // Py_Main uses argv[0] as sys.executable. The updater must see Realm.exe.
    wchar_t *args[] = {root, L"-I", L"-B", entry, NULL};
    int result = run ? run(4, args) : 1;
    if (running) CloseHandle(running);
    if (result) MessageBoxW(NULL, L"Realm could not start. Reinstall the complete Windows package.", L"Realm", MB_ICONERROR);
    return result;
}
