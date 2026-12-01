from pathlib import Path
source=Path('.test-native-lock/fallback-live.py').read_text().split('\nlock=str(ROOT/')[0]
source=source.replace("/'.test-native-lock/fallback'", "/'.test-native-lock/baseline'")
exec(compile(source,'fallback-driver-definitions','exec'))
cwd=WORK/'My -m';cwd.mkdir()
s=Server('before-after',global_args=['-C',cwd])
try:
 old=str(ROOT/'.test-native-lock/base-code/bin/fm-lock.sh')
 new=str(ROOT/'bin/fm-lock.sh')
 s.command('BASE: spaced directory with argv reader hidden grants PID-only lock',old,OWNER,expected=0)
 print('BASE LOCK', (s.home/'state/.lock').read_text().strip(),flush=True)
 assert not (s.home/'state/.lock-session').exists()
 s.command('BASE: another thread under same server inherits PID-only lock',old,OTHER,expected=0)
 before=(s.home/'state/.lock').read_bytes()
 s.command('TARGET: other thread cannot inherit same legacy PID lock',new,OTHER,expected=1)
 assert (s.home/'state/.lock').read_bytes()==before
 (s.home/'state/.lock').unlink()
 s.command('TARGET: same unreadable spaced launch cannot publish a fresh PID-only lock',new,OWNER,expected=1)
 assert not (s.home/'state/.lock').exists();assert not (s.home/'state/.lock-session').exists()
 print('CONFIRMED: reported unsafe behavior reproduces at base and is refused at target',flush=True)
finally:s.close()
