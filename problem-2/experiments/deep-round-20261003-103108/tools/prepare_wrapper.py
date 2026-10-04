from pathlib import Path
import sys
r=Path(__file__).resolve().parents[1]
v,name=sys.argv[1:]
assert all(c in "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_-" for c in v+name)
tests=r/'versions'/v/'测试代码'; out=r/'versions'/v/(name+'-src');out.mkdir(exist_ok=True)
s=(tests/'CMakeLists.txt').read_text().replace('test_spmm',name)
p=out/'CMakeLists.txt'
if p.exists(): assert p.read_text()==s
else: p.write_text(s)
for filename,target in {'solution_template.hip':tests/'solution_template.hip','ns_spmm.h':tests/'ns_spmm.h','test_spmm.hip':tests/'test_spmm.hip',name+'.hip':r/'validation'/(name+'.hip'),'next_validate.hip':r/'validation/next_validate.hip','deep_validate.hip':r/'validation/deep_validate.hip'}.items():
 p=out/filename
 if p.exists(): assert p.resolve()==target.resolve()
 else: p.symlink_to(target)
print(out)
