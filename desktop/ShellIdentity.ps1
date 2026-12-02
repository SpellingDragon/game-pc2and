if (-not ('StudioShell' -as [type])) {
Add-Type -TypeDefinition @'
using System;
using System.Runtime.InteropServices;
using System.Runtime.InteropServices.ComTypes;
public static class StudioShell {
 const string AppId="PC2Android.Studio.Desktop";
 [StructLayout(LayoutKind.Sequential, Pack=4)] public struct PROPERTYKEY { public Guid fmtid; public uint pid; }
 [StructLayout(LayoutKind.Explicit, Size=24)] public struct PROPVARIANT { [FieldOffset(0)] public ushort vt; [FieldOffset(8)] public IntPtr pwszVal; }
 [ComImport, Guid("886D8EEB-8CF2-4446-8D02-CDBA1DBDCF99"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)] public interface IPropertyStore {
  void GetCount(out uint count); void GetAt(uint i,out PROPERTYKEY key); void GetValue(ref PROPERTYKEY key,out PROPVARIANT value); void SetValue(ref PROPERTYKEY key,ref PROPVARIANT value); void Commit();
 }
 [ComImport, Guid("00021401-0000-0000-C000-000000000046")] public class ShellLink {}
 [DllImport("shell32.dll",CharSet=CharSet.Unicode)] static extern int SetCurrentProcessExplicitAppUserModelID(string id);
 [DllImport("shell32.dll")] static extern int SHGetPropertyStoreForWindow(IntPtr hwnd,ref Guid iid,[MarshalAs(UnmanagedType.Interface)] out IPropertyStore store);
 static void Put(IPropertyStore store,uint pid,string text) { PROPERTYKEY key=new PROPERTYKEY {fmtid=new Guid("9F4C2855-9F79-4B39-A8D0-E1D42DE1D5F3"),pid=pid}; PROPVARIANT v=new PROPVARIANT {vt=31,pwszVal=Marshal.StringToCoTaskMemUni(text)}; try{store.SetValue(ref key,ref v);}finally{Marshal.FreeCoTaskMem(v.pwszVal);} }
 public static void Init(){Marshal.ThrowExceptionForHR(SetCurrentProcessExplicitAppUserModelID(AppId));}
 public static void Shortcut(string path){object obj=new ShellLink();try{IPersistFile f=(IPersistFile)obj; f.Load(path,2); IPropertyStore store=(IPropertyStore)obj; Put(store,5,AppId);store.Commit();f.Save(path,true);}finally{Marshal.FinalReleaseComObject(obj);}}
 public static void Window(IntPtr hwnd,string exe){Guid iid=typeof(IPropertyStore).GUID; IPropertyStore store;Marshal.ThrowExceptionForHR(SHGetPropertyStoreForWindow(hwnd,ref iid,out store));try{Put(store,2,"\""+exe+"\"");Put(store,3,exe+",0");Put(store,4,"PC2Android Studio");Put(store,5,AppId);store.Commit();}finally{Marshal.ReleaseComObject(store);}}
}
'@
}
