import re, sys
sys.stdout.reconfigure(encoding='utf-8')

with open(r'd:\Projects\QC planner software\QC_PLANNER\QC_planner_antigravity-2\qc_alloc_club_productstrength.py', encoding='utf-8') as f:
    text = f.read()

actions = re.findall(r'\.addAction\([\'"]([^\'"]+)[\'"]\)', text)
texts = re.findall(r'\.setText\([\'"]([^\'"]+)[\'"]\)', text)
menus = re.findall(r'\.addMenu\([\'"]([^\'"]+)[\'"]\)', text)
btns = re.findall(r'QPushButton\([\'"]([^\'"]+)[\'"]\)', text)

print("--- UI Strings ---")
for x in sorted(set(actions + texts + menus + btns)):
    print(x)
