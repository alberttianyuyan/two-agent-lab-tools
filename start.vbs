Set fso = CreateObject("Scripting.FileSystemObject")
Set sh = CreateObject("WScript.Shell")
folder = fso.GetParentFolderName(WScript.ScriptFullName)
sh.CurrentDirectory = folder

pythonw = folder & "\.venv\Scripts\pythonw.exe"
If Not fso.FileExists(pythonw) Then
  pythonw = ""
  Set pipe = sh.Exec("where pythonw")
  If Not pipe.StdOut.AtEndOfStream Then
    pythonw = Trim(pipe.StdOut.ReadLine)
  End If
End If
If pythonw = "" Then
  MsgBox "Could not find pythonw.exe. Create .venv or install Python with Tcl/Tk.", 16, "Two Agent Lab"
  WScript.Quit 1
End If

app = folder & "\app.py"
sh.Run """" & pythonw & """ """ & app & """", 1, False
