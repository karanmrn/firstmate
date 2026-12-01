from pathlib import Path
src=Path('tests/fm-codex-session-lock-repro.py').read_text()
src=src.replace('REPO = pathlib.Path(__file__).resolve().parent.parent','REPO = pathlib.Path.cwd()')
src=src.replace("    for name in ('state', 'data', 'config', 'projects', 'fakebin'):","    subprocess.run([str(REPO/'bin/fm-lab-home.sh'), 'create', str(home)], check=True, stdout=subprocess.DEVNULL)\n    for name in ('fakebin',):")
src=src.replace("        live_env = env | {'CODEX_HOME': str(codex_home), 'PATH': BASE['PATH']}","""        live_env = env | {'CODEX_HOME': str(codex_home), 'PATH': BASE['PATH'], 'HOME': str(home)}
        for name in ('NO_MISTAKES_GATE','FM_GATE_REFUSE_BYPASS','CODEX_SESSION_ID','CODEX_THREAD_ID'):
            live_env.pop(name, None)
""")
needle="            print('ok - '+version+': distinct native hook identities sharing one server preserve one lock owner')"
addition='''            print('PRODUCT:', version, flush=True)
            print('SERVER PID:', process.pid, flush=True)
            for identity in identities:
                print('SESSIONSTART', identity, (home / ('state/'+identity+'.startup')).read_text(), flush=True)
            print('PERSISTED LOCK:', (home/'state/.lock').read_text().strip(), flush=True)
            print('PERSISTED IDENTITY:', (home/'state/.lock-session').read_text().strip(), flush=True)
            command_id=100
            def command(label, command, identity=identities[0], thread=None, expected=0, path=None):
                global command_id
                command_id += 1
                overrides={'CODEX_SESSION_ID': identity, 'CODEX_THREAD_ID': thread or identity}
                if path: overrides['PATH']=path
                send(command_id, 'command/exec', {'command':['/bin/bash','-c',command],
                    'cwd':str(home),'env':overrides,'sandboxPolicy':{'type':'dangerFullAccess'},'timeoutMs':20000})
                result=response(command_id)
                print('COMMAND:', label, json.dumps(result), flush=True)
                assert result['exitCode']==expected, (label,result)
                return result
            lock=shlex.quote(str(home/'bin/fm-lock.sh'))
            own='. '+shlex.quote(str(home/'bin/fm-session-lock-lib.sh'))+'; fm_session_lock_owned_by_self "$FM_HOME/state"'
            checkpoint=shlex.quote(str(home/'bin/fm-watch-checkpoint.sh'))+' --seconds 1'
            snapshot=[(home/'state/.lock').read_bytes(),(home/'state/.lock-session').read_bytes()]
            command('same native session re-entry', lock)
            command('competing native session', lock, identities[1], expected=1)
            command('descendant thread cannot own root lock',own,thread=identities[1],expected=1)
            command('missing native identity',lock,None,expected=1)
            command('malformed native identity',lock,'malformed',expected=1)
            command('foreign checkpoint refuses before watcher',checkpoint,identities[1],expected=1)
            command('descendant checkpoint refuses before watcher',checkpoint,thread=identities[1],expected=1)
            (home/'state/task.meta').write_text('project=fixture\\n')
            fallback=home/'state/.codex-park-fallback'
            for optin in (False,True):
                if optin: (home/'config/codex-stop-park').touch()
                fallback.write_text(identities[1]+'\\n')
                payload=json.dumps({'session_id':identities[1],'stop_hook_active':False})
                for guard in ('fm-turnend-guard.sh','fm-codex-stop-park.sh --guard'):
                    script,args=(guard.split(' ',1)+[''])[:2]
                    result=command('foreign Stop '+guard+' opted_in='+str(optin),
                        'printf %s '+shlex.quote(payload)+' | '+shlex.quote(str(home/'bin'/script))+' '+args,identities[1])
                    assert 'OWNED BY ANOTHER LIVE SESSION' in result['stdout'], result
                assert fallback.read_text()==identities[1]+'\\n'
            assert snapshot==[(home/'state/.lock').read_bytes(),(home/'state/.lock-session').read_bytes()]
            (home/'state/.lock-session').unlink()
            command('legacy shared-PID owner cannot be guessed',lock,expected=1)
            assert not (home/'state/.lock-session').exists()
            (home/'state/.lock-session').write_bytes(snapshot[1])
            (home/'state/.lock').unlink()
            (home/'state/owner-pid').write_bytes(snapshot[0])
            (home/'state/.lock').symlink_to(home/'state/owner-pid')
            command('symlinked lock cannot prove ownership',own,expected=1)
            command('symlinked lock cannot be acquired',lock,expected=1)
            (home/'state/.lock').unlink()
            (home/'state/.lock').write_text('99999999\\n')
            command('descendant cannot reclaim dead native owner',lock,thread=identities[1],expected=1)
            command('verified new session reclaims dead owner',lock,identities[1])
            command('reclaimed session owns new lock',own,identities[1])
            assert (home/'state/.lock-session').read_text().strip()=='codex-native:'+identities[1]
            print('FINAL LOCK:', (home/'state/.lock').read_text().strip(), (home/'state/.lock-session').read_text().strip(), flush=True)
            print('PASS: native contention, guard isolation, and safe recovery',flush=True)
'''
assert needle in src
src=src.replace(needle,addition)
Path('.test-native-lock/live-driver.py').write_text(src)
