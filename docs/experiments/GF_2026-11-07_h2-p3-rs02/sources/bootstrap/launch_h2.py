import os,json,subprocess,time,hashlib,shutil
from pathlib import Path
root=Path.cwd()
run=root/'results/glass_convergence/GF_2026-11-07_h2-p3-rs02'
python=str(root/'.venv/bin/python')
env=dict(os.environ,PYTHONPATH=str(root/'results/rs02_h2_setup/python-packages')+':'+str(root/'scripts'),OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='1',MKL_NUM_THREADS='1')
reg=json.loads((root/'results/rs02_h2_setup/source_registration.json').read_text())
reg.update(remote_commit=subprocess.check_output(['git','rev-parse','HEAD'],text=True).strip(),remote_modifications=subprocess.check_output(['git','status','--short'],text=True),hostname=os.uname().nodename,plan=json.loads((root/'configs/glass_h2_rs02.json').read_text()),mesh_inventory=json.loads((run/'export/inventory.json').read_text()))
reg['binary_sha256']=hashlib.sha256(Path(reg['plan']['palace']).read_bytes()).hexdigest()
reg['python_environment']=subprocess.check_output([python,'-c','import sys,numpy,scipy,gmsh,shapely,yaml; print(sys.version);print(numpy.__version__,scipy.__version__,gmsh.__version__,shapely.__version__,yaml.__version__)'],env=env,text=True)
reg['spack_version']=subprocess.check_output([str(root.parent/'spack/bin/spack'),'--version'],text=True).strip()
snapshot=run/'sources'
for name in ['scripts/run_glass_h2_rs02.py','scripts/notify_simulation_completion.py','scripts/glass_geometry.py','scripts/validate_glass_geometry.py','scripts/validate_e3_geometry.py','scripts/e4_diagnostics.py','configs/hardware_glass_top_ground_v1.yaml','configs/hardware.yaml','configs/glass_h2_rs02.json']:
    p=snapshot/name;p.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(root/name,p)
reg['remote_source_sha256']={str(p.relative_to(snapshot)):hashlib.sha256(p.read_bytes()).hexdigest() for p in snapshot.rglob('*') if p.is_file()}
(run/'registration.json').write_text(json.dumps(reg,indent=2))
private=root/'results/rs02_h2_setup/private_topic.json';private.chmod(0o600)
conf=dict(topic=json.loads(private.read_text())['topic'],run=str(run),record=str(run/'record'))
config=run/'notification_config.json';config.write_text(json.dumps(conf));config.chmod(0o600)
subprocess.run([python,str(root/'scripts/notify_simulation_completion.py'),'--config',str(config),'--test'],env=env,check=True)
log=(run/'campaign.log').open('x')
p=subprocess.Popen([python,str(root/'scripts/run_glass_h2_rs02.py')],cwd=root,env=env,stdin=subprocess.DEVNULL,stdout=log,stderr=subprocess.STDOUT,start_new_session=True)
for _ in range(100):
    if (run/'controller.json').exists():break
    if p.poll() is not None:raise RuntimeError('Controller exited on startup')
    time.sleep(.1)
ident=json.loads((run/'controller.json').read_text())
conf.update(controller_pid=ident['pid'],controller_start_ticks=ident['start_ticks']);config.write_text(json.dumps(conf))
w=subprocess.Popen([python,str(root/'scripts/notify_simulation_completion.py'),'--config',str(config)],cwd=root,env=env,stdin=subprocess.DEVNULL,stdout=(run/'notification.log').open('x'),stderr=subprocess.STDOUT,start_new_session=True)
print(json.dumps(dict(controller_pid=p.pid,watcher_pid=w.pid,run=str(run))))
