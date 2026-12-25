Set fso = CreateObject("Scripting.FileSystemObject")
Set sh = CreateObject("WScript.Shell")
d = fso.GetParentFolderName(WScript.ScriptFullName)
sh.CurrentDirectory = d
py = d & "\.venv\Scripts\pythonw.exe"
If fso.FileExists(py) And fso.FolderExists(d & "\.venv\Lib\site-packages\torch") Then
  sh.Run """" & py & """ main.py", 0, False
Else
  sh.Run """" & d & "\run_windows.bat""", 1, False
End If
