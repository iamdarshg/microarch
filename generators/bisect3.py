import os,sys,subprocess,tempfile
sys.path.insert(0,r"D:\codeporjects\small-board\generators")
import kicad_sch as K
CLI=r"C:\Program Files\KiCad\9.0\bin\kicad-cli.exe"
d=tempfile.mkdtemp(prefix="bisect3-")
def chk(tag,builder):
    s=K.Sch(tag,"",root_uuid=K.uid("b|root"))
    builder(s)
    p=os.path.join(d,tag+".kicad_sch"); open(p,"w",encoding="utf-8").write(s.render())
    r=subprocess.run([CLI,"sch","export","pdf","--output",os.path.join(d,tag+".pdf"),p],capture_output=True,text=True)
    print(("PASS" if r.returncode==0 else "FAIL"),tag,(r.stderr or r.stdout).strip()[:200])
chk("a_newline_text", lambda s: s.text("one\ntwo",25.4,20.32))
chk("b_escaped_newline", lambda s: s.text("one\\ntwo",25.4,20.32))
def c(s):
    s.use("Device:R_Small")
    s.comp("Device:R_Small","R1","10k",63.5,38.1,fields={"LCSC":("C25744",True)})
chk("c_extra_prop", c)
