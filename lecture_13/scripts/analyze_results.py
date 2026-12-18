"""Recompute every PASS from saved actual messages/metrics; make exportable figures."""
import argparse,csv,json,math,sys
from pathlib import Path
from output_paths import new_dir, new_file, latest_path
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'src'))
from lidar_math import beam_height,roundtrip_time_ns,adjacent_ray_spacing
p=argparse.ArgumentParser();p.add_argument('--results',default='results');a=p.parse_args();result=latest_path(ROOT/a.results)
figdir=result/'figures';figdir.mkdir(parents=True,exist_ok=True)
plt.rcParams.update({'font.family':'DejaVu Sans','font.size':12,'axes.spines.top':False,'axes.spines.right':False,'figure.facecolor':'white','savefig.facecolor':'white'})
colors={'empty':'#64748b','low_box':'#0284c7','tall_box':'#ea580c'}
def save(fig,name,concept=False):
    fig.text(.5,.015,'Geometry illustration (not sensor data)' if concept else 'Isaac Sim / ROS 2 | LiDAR measurements | SI units',ha='center',fontsize=9,color='#475569')
    fig.tight_layout(rect=[0,.045,1,1]);fig.savefig(figdir/name,dpi=180);plt.close(fig)
def frequency(rows,key):
    d=np.diff([r[key] for r in rows]);return float(1/np.median(d)) if len(d) and np.median(d)>0 else None
rows=[];data={}
for case in ['empty','low_box','tall_box']:
    d=latest_path(result/case);meta=json.loads((d/'metadata.json').read_text());cfg=meta['config']
    s=json.loads((d/'processed/scan_metrics.json').read_text());c=json.loads((d/'processed/cloud_metrics.json').read_text())
    height=cfg['sensor_height_m']
    expected=cfg['box_front_distance_m'] if meta['box_height_m']>height else cfg['background_front_distance_m']
    scan_ok=len(s)>=5 and all(v['count']>0 and abs(v['forward_x_median_m']-expected)<=cfg['front_distance_tolerance_m'] for v in s)
    cloud_ok=len(c)>=5 and all(v['box_roi_points']==0 if case=='empty' else v['box_roi_points']>=cfg['minimum_box_points'] for v in c)
    if case=='tall_box':cloud_ok=cloud_ok and all(v['box_roi_z_world_max_m']-v['box_roi_z_world_min_m']>.1 for v in c)
    p2=meta['profiles']['2d'];p3=meta['profiles']['3d']
    geometry_ok=np.allclose(p2['world_position_m'],p3['world_position_m'],atol=1e-6) and abs(p2['world_position_m'][2]-height)<1e-6 and p3['full_scan']
    timing_ok=all(pr['changes']['omni:sensor:tickRate']['used']==pr['changes']['omni:sensor:Core:scanRateBaseHz']['used'] for pr in [p2,p3])
    freshness_ok=all(len(v)>=5 and np.min(np.diff([r['stamp_s'] for r in v]))>=.099 for v in [s,c]) and 'discarded_repeated_or_early_messages' in meta
    all_ok=scan_ok and cloud_ok and geometry_ok and timing_ok and freshness_ok and not meta['collector_errors']
    zmins=[v['box_roi_z_world_min_m'] for v in c if v['box_roi_z_world_min_m'] is not None];zmaxs=[v['box_roi_z_world_max_m'] for v in c if v['box_roi_z_world_max_m'] is not None]
    row={'case':case,'status':'PASS' if all_ok else 'FAIL','box_height_m':meta['box_height_m'],'box_front_sensor_x_m':1.,'box_front_world_x_m':meta['box_front_world_x_m'],'sensor_world_z_m':height,
         'scan_count':len(s),'cloud_count':len(c),'front_valid_rays_min':min((v['count'] for v in s),default=0),
         'front_range_min_m':min((v['range_min_m'] for v in s if v['range_min_m'] is not None),default=None),
         'front_range_median_m':float(np.median([v['range_median_m'] for v in s])) if s else None,
         'front_range_max_m':max((v['range_max_m'] for v in s if v['range_max_m'] is not None),default=None),
         'front_x_median_m':float(np.median([v['forward_x_median_m'] for v in s])) if s else None,
         'front_x_expected_m':expected,'front_x_error_m':float(np.median([v['forward_x_median_m'] for v in s])-expected) if s else None,
         'cloud_roi_points_min':min((v['box_roi_points'] for v in c),default=0),'cloud_roi_points_max':max((v['box_roi_points'] for v in c),default=0),
         'cloud_roi_world_z_min_m':min(zmins) if zmins else None,'cloud_roi_world_z_max_m':max(zmaxs) if zmaxs else None,
         'cloud_roi_x_error_m':float(np.median([v['box_roi_x_error_m'] for v in c if v['box_roi_x_error_m'] is not None])) if zmins else None,
         'scan_stamp_hz':frequency(s,'stamp_s'),'cloud_stamp_hz':frequency(c,'stamp_s'),'scan_arrival_hz':frequency(s,'arrival_monotonic_s'),'cloud_arrival_hz':frequency(c,'arrival_monotonic_s'),
         'frame_id':'base_scan','scan_check':scan_ok,'cloud_check':cloud_ok,'geometry_check':geometry_ok,'timing_config_check':timing_ok,'fresh_scans_check':bool(freshness_ok),'raw_path':str(d.relative_to(ROOT)/'raw')}
    rows.append(row);data[case]={'meta':meta,'scan':s,'cloud':c,'dir':d}
with (result/'summary.csv').open('w') as f:
    w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
(result/'summary.json').write_text(json.dumps(rows,indent=2))

fig,ax=plt.subplots(figsize=(11,5.7))
for case in data:
    xy=np.loadtxt(data[case]['dir']/'processed/scan_000_xy.csv',delimiter=',',skiprows=1)
    angle=np.degrees(np.arctan2(np.sin(xy[:,1]),np.cos(xy[:,1])));mask=(abs(angle)<=30)&(xy[:,5]>0);order=np.argsort(angle[mask])
    ax.plot(angle[mask][order],xy[mask,2][order],label=case,color=colors[case],lw=2)
ax.axvspan(-5,5,color='#94a3b8',alpha=.15,label='front ROI +/-5 deg');ax.set(xlabel='Azimuth (deg)',ylabel='Range (m)',title=f'Horizontal scan | sensor height {height:.2f} m',ylim=(0,3.3));ax.grid(alpha=.2);ax.legend();save(fig,'L13-07_scan_comparison.png')

fig,axs=plt.subplots(1,2,figsize=(12,5.5))
for ax,case in zip(axs,['low_box','tall_box']):
    xy=np.loadtxt(data[case]['dir']/'processed/scan_000_xy.csv',delimiter=',',skiprows=1);valid=xy[:,5]>0
    ax.scatter(xy[valid,3],xy[valid,4],s=4,c=colors[case],label='actual LaserScan -> XY')
    ax.add_patch(Rectangle((1,-.15),.2,.3,fill=False,color='#0f172a',lw=2,label='box footprint'))
    ax.plot(0,0,'k^',label='base_scan');ax.set(xlim=(-.4,3.3),ylim=(-1,1),xlabel='X front (m)',ylabel='Y left (m)',title=case,aspect='equal');ax.grid(alpha=.2)
axs[0].legend(fontsize=9);fig.suptitle('L13-14 | x = r cos(theta), y = r sin(theta) | base_scan');save(fig,'L13-14_xy_measured.png')

fig,axs=plt.subplots(2,2,figsize=(12,8))
for col,case in enumerate(['low_box','tall_box']):
    arr=np.load(data[case]['dir']/'processed/cloud_000.npz');xyz=arr['xyz'][arr['valid']];h=data[case]['meta']['box_height_m']
    # Show actual front corridor points; visibility filtering never enters metrics.
    q=xyz[(xyz[:,0]>.5)&(xyz[:,0]<1.5)&(abs(xyz[:,1])<.35)];world_z=q[:,2]+data[case]['meta']['config']['sensor_height_m']
    axs[0,col].scatter(q[:,0],q[:,1],c=world_z,cmap='viridis',s=2,vmin=0,vmax=.35)
    axs[0,col].add_patch(Rectangle((1,-.15),.2,.3,fill=False,color='#ea580c',lw=2));axs[0,col].set(xlabel='X sensor (m)',ylabel='Y sensor (m)',title=case+' | top',xlim=(.7,1.35),ylim=(-.3,.3))
    axs[1,col].scatter(q[:,0],world_z,c=world_z,cmap='viridis',s=2,vmin=0,vmax=.35)
    axs[1,col].add_patch(Rectangle((1,0),.2,h,fill=False,color='#ea580c',lw=2));axs[1,col].axhline(.005,color='#dc2626',ls=':',label='floor excluded below 5 mm')
    axs[1,col].set(xlabel='X sensor (m)',ylabel='Z world (m)',title=case+' | side',xlim=(.7,1.35),ylim=(-.02,.4));axs[1,col].grid(alpha=.2)
fig.suptitle('L13-08 | Measured 3D returns around the box | color = world Z');save(fig,'L13-08_cloud_top_side.png')

fig,ax=plt.subplots(figsize=(12,3.8));ax.axis('off')
table=[[r['case'],f"{r['box_height_m']:.2f}",f"{r['front_x_median_m']:.4f}",f"{r['cloud_roi_points_min']}–{r['cloud_roi_points_max']}",'-' if r['cloud_roi_world_z_min_m'] is None else f"{r['cloud_roi_world_z_min_m']:.3f}–{r['cloud_roi_world_z_max_m']:.3f}",r['status']] for r in rows]
t=ax.table(cellText=table,colLabels=['Case','Box height (m)','2D front X (m)','3D front ROI points','3D world Z (m)','Result'],loc='center',cellLoc='center');t.auto_set_font_size(False);t.set_fontsize(11);t.scale(1,2.3)
ax.set_title('LiDAR height comparison | Actual measurements across 10 full scans per sensor / case');save(fig,'lidar_height_results.png')

fig,ax=plt.subplots(figsize=(10,4.8));ax.set_xlim(-.2,3.5);ax.set_ylim(-.8,.8);ax.axis('off')
ax.annotate('',(3,.25),(0,.25),arrowprops={'arrowstyle':'->','lw':3,'color':'#0284c7'});ax.annotate('',(0,-.1),(3,-.1),arrowprops={'arrowstyle':'->','lw':3,'color':'#ea580c'})
ax.text(0,.5,'LiDAR',ha='center',fontsize=18);ax.text(3,.5,'Wall',ha='center',fontsize=18);ax.text(1.5,.36,'outbound 3 m',ha='center');ax.text(1.5,-.32,'return 3 m',ha='center');ax.text(1.5,-.64,f'Round trip: 6 m / 299,792,458 m/s = {roundtrip_time_ns(3):.3f} ns',ha='center',fontsize=17);ax.set_title('L13-05 | Time of flight');save(fig,'L13-05_tof_concept.png',True)

fig,axs=plt.subplots(1,2,figsize=(12,4.8))
elev=min(data['low_box']['meta']['profiles']['3d']['elevations_deg'],key=lambda e:abs(e+10))
for ax,h in zip(axs,[.05,.35]):
    x=np.linspace(0,1.3,200);ax.plot(x,np.full_like(x,height),c='#ea580c',label='2D: 0 deg');ax.plot(x,height+x*np.tan(np.radians(elev)),c='#0284c7',label=f'3D: {elev:.2f} deg (profile)')
    ax.add_patch(Rectangle((1,0),.2,h,color='#94a3b8',alpha=.7));ax.plot(0,height,'ko');ax.axhline(0,c='k');ax.set(xlim=(-.08,1.35),ylim=(-.03,.42),xlabel='Horizontal X from sensor (m)',ylabel='World Z (m)',title=f'Box height = {h:.2f} m');ax.grid(alpha=.2)
axs[0].legend(fontsize=10);fig.suptitle(f'L13-07/08 | Predicted ray at x=1 m: z={beam_height(1,elev,height):.4f} m');save(fig,'L13-07_08_beam_geometry.png',True)

fig,ax=plt.subplots(figsize=(10,5));dist=np.linspace(0,10,101)
for deg in [1,.25]:ax.plot(dist,[1000*adjacent_ray_spacing(d,deg) for d in dist],label=f'{deg} deg')
ax.set(xlabel='Distance (m)',ylabel='Neighboring ray chord spacing (mm)',title='L13-10 | Same angular step, wider gaps at longer range');ax.grid(alpha=.2);ax.legend();save(fig,'L13-10_angular_spacing.png',True)

scan_meta=json.loads((data['tall_box']['dir']/'raw/scan_000.json').read_text());cloud_meta=json.loads((data['low_box']['dir']/'raw/cloud_000.json').read_text())
fig,ax=plt.subplots(figsize=(11,6));ax.axis('off');front=data['tall_box']['scan'][0]
text='sensor_msgs/msg/LaserScan\n\n'+json.dumps(scan_meta,indent=2)+'\n\n'+f"front index = {front['front_index']} | actual angle = {front['front_angle_rad']:.9f} rad\nrange at front index = {front['front_range_m']:.6f} m\ntheta[i] = angle_min + i * angle_increment"
ax.text(.03,.98,text,va='top',family='monospace',fontsize=11);save(fig,'L13-13_laserscan_fields.png')
fig,ax=plt.subplots(figsize=(11,6.4));ax.axis('off');tf=data['low_box']['meta']
text='sensor_msgs/msg/PointCloud2\n\n'+f"header.frame_id: {cloud_meta['header']['frame_id']}\nstamp: {cloud_meta['header']['stamp']}\n\nFIELDS (actual message)\n"
for field in cloud_meta['fields']:text+=f"  {field['name']}: offset={field['offset']}, datatype={field['datatype']} (FLOAT32), count={field['count']}\n"
text+='\n'+''.join(f"{key}: {cloud_meta[key]}\n" for key in ['width','height','point_step','row_step','is_bigendian','is_dense'])
text+=f"\nworld -> base_link: {tf['base_link_world_m']} m\nbase_link -> base_scan: {tf['base_link_to_sensor_m']} m\n\nXYZ stored in base_scan; world Z = local Z + {height:.2f} m\nIntensity is absent in this captured message."
ax.text(.03,.98,text,va='top',family='monospace',fontsize=12);save(fig,'L13-15_pointcloud_fields_tf.png')
print(json.dumps(rows,indent=2));raise SystemExit(0 if all(r['status']=='PASS' for r in rows) else 1)
