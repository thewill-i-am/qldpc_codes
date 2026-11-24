"""Analytic, source-only preflight for an actual geometry-distance study."""

import hashlib
import json

import numpy as np
from shapely import affinity, wkt
from shapely.geometry import LineString, Point, box
from shapely.ops import unary_union
import yaml


def load(path):
    return json.loads(path.read_text())


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def geometry_candidate(geometry,base,config,distance):
    """Rigidly translate archived nominal polygons; never rescale them."""
    g=config['geometry']; nominal=g['reference_spacing_um']; tol=g['coordinate_tolerance_um']
    if not np.isfinite(distance) or distance not in g['spacings_um']:
        raise ValueError('Only the registered finite spacing grid is admitted')
    length=base['geometry']['cross_length']['value']; gap=base['geometry']['cross_gap']['value']
    if distance-2*gap < g['minimum_interrow_ground_strip_um']-tol:
        raise ValueError('Insufficient ground strip between row clearances')
    px=(2*length+g['intended_tip_gap_um'])/1000
    py=(2*length+nominal)/1000
    metals={}; clearances={}; junctions={}
    for node in base['geometry']['nodes']:
        sign=-1 if node['row']=='lower' else 1
        center=Point((-1 if node['column']=='left' else 1)*px/2,sign*py/2)
        rows=[r for r in geometry['polygons'] if not r['subtract'] and wkt.loads(r['wkt']).contains(center)]
        if len(rows)!=1: raise ValueError('Ambiguous nominal signal ownership')
        component=rows[0]['component']; name=node['id']; offset=sign*(distance-nominal)/2000
        cut=[r for r in geometry['polygons'] if r['subtract'] and r['component']==component]
        jj=[r for r in geometry['jj_rows'] if r['component']==component]
        if len(cut)!=1 or len(jj)!=1: raise ValueError('Missing nominal clearance/junction')
        metals[name]=affinity.translate(wkt.loads(rows[0]['wkt']),yoff=offset)
        clearances[name]=affinity.translate(wkt.loads(cut[0]['wkt']),yoff=offset)
        junctions[name]=affinity.translate(wkt.loads(jj[0]['wkt']),yoff=offset)
    sx,sy=np.asarray(g['chip_size_um'])/1000
    cx,cy=np.asarray(g['chip_center_um'])/1000
    chip=box(cx-sx/2,cy-sy/2,cx+sx/2,cy+sy/2)
    opening=unary_union(list(clearances.values())); ground=chip.difference(opening)
    if not chip.contains(opening) or not ground.is_valid or ground.geom_type!='Polygon':
        raise ValueError('Clearance clipping or disconnected coplanar ground')
    intended=[metals[a].distance(metals[b])*1000 for a,b in base['geometry']['intended_edges']]
    overlaps=[]
    for a,b in base['geometry']['intended_edges']:
        edges=[]
        for shape,x in [(metals[a],metals[a].bounds[2]),(metals[b],metals[b].bounds[0])]:
            edges.append(shape.intersection(LineString([(x,shape.bounds[1]),(x,shape.bounds[3])])).bounds)
        overlaps.append((min(e[3] for e in edges)-max(e[1] for e in edges))*1000)
    row_distances=[metals['X0'].distance(metals['X1'])*1000,metals['D4'].distance(metals['D5'])*1000]
    if max(abs(v-g['intended_tip_gap_um']) for v in intended)>tol or max(abs(v-distance) for v in row_distances)>tol:
        raise ValueError('Measured edge gaps disagree with declared geometry')
    if max(abs(v-g['intended_tip_overlap_um']) for v in overlaps)>tol:
        raise ValueError('Intended tip overlap changed')
    for name,jj in junctions.items():
        if abs(jj.length*1000-gap)>tol or min(Point(p).distance(metals[name]) for p in jj.coords)*1000>tol or min(Point(p).distance(ground) for p in jj.coords)*1000>tol:
            raise ValueError('Symbolic junction no longer joins signal and ground boundaries')
    bounds=opening.bounds
    margins=[(bounds[0]-chip.bounds[0])*1000,(chip.bounds[2]-bounds[2])*1000,
             (bounds[1]-chip.bounds[1])*1000,(chip.bounds[3]-bounds[3])*1000]
    return dict(spacing_um=distance,status='PASS_ANALYTIC_POLYGONS_ONLY',units='mm',chip_bounds_mm=list(chip.bounds),
        intended_gaps_um=intended,intended_tip_overlaps_um=overlaps,row_edge_gaps_um=row_distances,interrow_ground_strip_um=distance-2*gap,
        clearance_to_chip_edge_um=margins,signal_areas_mm2={k:v.area for k,v in metals.items()},
        signal_wkt={k:v.wkt for k,v in metals.items()},clearance_wkt={k:v.wkt for k,v in clearances.items()},
        junction_wkt={k:v.wkt for k,v in junctions.items()},ground_wkt=ground.wkt,
        mesh_generated=False,capacitance_extracted=False)


def inverse_jacobian(C):
    """All ten symmetric Maxwell directions; no pL derivative is asserted."""
    C=np.asarray(C,float)
    if C.shape!=(4,4) or not np.all(np.isfinite(C)) or not np.allclose(C,C.T,rtol=0,atol=1e-25) or np.linalg.eigvalsh(C).min()<=0:
        raise ValueError('Need a finite symmetric positive-definite four-terminal C')
    inverse=np.linalg.inv(C); rows=[]
    for i in range(4):
        for j in range(i,4):
            direction=np.zeros((4,4)); direction[i,j]=1; direction[j,i]=1
            rows.append(dict(indices=[i,j],derivative_per_F2=(-inverse@direction@inverse).tolist(),
                direction='one diagonal entry' if i==j else 'both symmetric off-diagonal entries'))
    return dict(condition_number_2=float(np.linalg.cond(C)),directions=rows,
        definition='d(C^-1)/dx = -C^-1 (dC/dx) C^-1; x in F',
        decoded_risk_sensitivity_established=False,capacitance_entry_tolerance_F=None)


def preflight(root,config):
    paths={k:root/name for k,name in config['sources'].items()}
    em=load(paths['accepted_em']); stack=yaml.safe_load(paths['stack'].read_text()); base=yaml.safe_load(paths['base_contract'].read_text())
    for path,key in [('stack','physics_contract_sha256'),('base_contract','static_circuit_contract_sha256')]:
        if sha(paths[path])!=em[key]: raise ValueError('Frozen accepted source hash changed: '+path)
    for key,source in [('geometry','nominal_geometry')]:
        if sha(paths[source])!=stack[key]['source_geometry_sha256']: raise ValueError('Frozen nominal polygons changed')
    for field,digest in [('source_result','source_result_sha256'),('acceptance_record','acceptance_record_sha256')]:
        if sha(root/em[field])!=em[digest]: raise ValueError('Accepted EM provenance changed')
        paths[field]=root/em[field]
    if load(paths['source_result'])['matrix']['C_F']!=em['C_F']:
        raise ValueError('Accepted C differs from its raw extraction')
    plan=load(paths['geometry_plan']); solver=load(paths['solver_config']); physics=config['physics']; g=config['geometry']
    if em['status']!='OWNER_ACCEPTED_FINAL' or em['terminal_order']!=g['terminal_order'] or base['geometry']['terminal_order']!=g['terminal_order']:
        raise ValueError('Nominal selection/terminal order mismatch')
    stim_by_name={n['id']:n['stim_id'] for n in base['geometry']['nodes']}
    if g['stim_order']!=[stim_by_name[n] for n in g['terminal_order']]:
        raise ValueError('Physical-to-Stim ownership changed')
    if g['reference_spacing_um']!=stack['geometry']['nominal_pair_spacing']['value'] or len(set(g['spacings_um']))!=4 or g['reference_spacing_um'] not in g['spacings_um']:
        raise ValueError('Need four unique registered distances including the nominal anchor')
    budgets=config['numerical']['contrast_variation_budget']
    if not np.isclose(budgets['EM']+budgets['dynamics'],budgets['total'],rtol=0,atol=1e-15) or budgets['total']>config['numerical']['relative_contrast_fraction']*config['numerical']['resolved_contrast_floor']+1e-15:
        raise ValueError('Contrast precision allocation exceeds the registered resolution rule')
    if g['chip_size_um']!=stack['geometry']['chip_size']['value'] or g['chip_center_um']!=[0,0]:
        raise ValueError('The fixed-chip family must reproduce the accepted nominal footprint')
    for name in ('silicon','glass'):
        layer=stack['stack']['substrate' if name=='silicon' else 'cover']
        if physics[name+'_thickness_um']!=layer['thickness']['value'] or physics[name+'_relative_permittivity']!=layer['relative_permittivity']['value']:
            raise ValueError('Stack/material mismatch')
    if physics['EJmax_over_h_GHz']!=[stack['retained_physics']['EJmax_over_h_GHz'][n] for n in g['terminal_order']]:
        raise ValueError('EJ must not be refitted to geometry')
    if physics['junction_capacitance_total_fF']!=stack['retained_physics']['junction_capacitance_total_fF'] or physics['readout_control_load_fF']!=stack['retained_physics']['readout_control_capacitive_load_fF']:
        raise ValueError('Load/CJ mismatch')
    if physics['exterior_padding_um']!={k:plan['exterior'][v] for k,v in [('lateral','lateral_padding_um'),('below_substrate','below_substrate_um'),('above_top_ground','above_top_ground_um')]}:
        raise ValueError('Primary computational enclosure changed')
    if solver['Solver']['Order']!=config['numerical']['initial_field_order'] or solver['Solver']['Linear']['Tol']!=config['numerical']['linear_residual_target'] or plan['mesh']['in_plane_near_um']!=config['numerical']['initial_mesh_near_um']:
        raise ValueError('Initial numerical settings disagree with the accepted run')
    physical=load(paths['nominal_physical_reference'])['best']; metrics=physical['cycles'][0]['metrics']; targets=config['functionality']
    gate_checks=dict(overlap=metrics['average_target_overlap']>=targets['minimum_average_target_overlap'],
        average_leakage=metrics['average_final_leakage']<=targets['maximum_average_final_leakage'],
        worst_leakage=metrics['worst_final_leakage']<=targets['maximum_worst_final_leakage'])
    candidates=[geometry_candidate(load(paths['nominal_geometry']),base,config,d) for d in g['spacings_um']]
    same_area=[r['signal_areas_mm2'] for r in candidates]
    if any(max(abs(r[n]-same_area[0][n]) for n in g['terminal_order'])>1e-12 for r in same_area):
        raise ValueError('Rigid translation changed island area')
    return dict(study_id=config['study_id'],status='PASS_REGISTRATION_AND_ANALYTIC_GEOMETRY_ONLY',
        source_sha256={p.relative_to(root).as_posix():sha(p) for p in paths.values()},
        candidates=candidates,conditioning=inverse_jacobian(em['C_F']),
        nominal_gate_screen=dict(status='PASS' if all(gate_checks.values()) else 'FAIL_EXISTING_ASPIRATIONS',checks=gate_checks,metrics=metrics,duration_ns=physical['physical_duration_ns']),
        readiness=dict(analytic_geometry=True,layered_mesh_adapter=False,host_resource_registration=False,
            downstream_EM_precision_established=False,matched_stack_distance_series=False,physical_gate_criteria_met=all(gate_checks.values()),PDE_admitted=False),
        blockers=['Spacing-aware layered mesh adapter and mesh/terminal audit not yet implemented',
            'Measured host/time/RSS/disk forecast and executable S1 limits not registered',
            'Decoded-contrast response to EM numerical variation not established',
            'Nominal fixed-control gate aspirations fail; diagnostic risk is not acceptable-spacing admission'],
        new_PDE_jobs=0,new_dynamics_jobs=0,new_sampling_shots=0,
        safe_spacing_um=None,smallest_admissible_tested_spacing_um=None,distance_factor_two_threshold_um=None)
