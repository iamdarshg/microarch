import os,sys,pcbnew as p,collections,json,hashlib
from pathlib import Path
s=Path(sys.argv[1])
b=p.LoadBoard(str(s/'filled-candidate.kicad_pcb'));b.BuildConnectivity();c=b.GetConnectivity();fp={f.GetReference():f for f in b.GetFootprints()};vias=[q for q in b.GetTracks() if isinstance(q,p.PCB_VIA)];by={q.m_Uuid.AsString():q for q in vias}
targets=[('4afe503d-b1a5-566e-b9dd-c85fe187b612','R108','1',p.In6_Cu),('ac56c948-bb2c-57a3-97c0-d10bc9dc97c4','C325','1',p.In4_Cu),('ba25c15d-021a-5e08-ab59-97ab3071c435','C503','1',p.In4_Cu),('33c9247f-c83f-587b-8aa9-c21181b9fdfe','C506','1',p.In6_Cu),('29b0e17c-4a54-5693-b8e4-26acace64a92','C504','1',p.In4_Cu),('fc5a8eb8-a3d5-54d4-98fd-7dbe0903aecb','R201','2',p.In3_Cu),('f602d40b-0b1b-5060-8e8b-a7dfbd1710b0','R206','1',p.In3_Cu)]
layers=[p.F_Cu,p.In1_Cu,p.In2_Cu,p.In3_Cu,p.In4_Cu,p.In5_Cu,p.In6_Cu,p.B_Cu];result=[]
for u,ref,n,inner in targets:
 via=by[u];pad=next(q for q in fp[ref].Pads() if q.GetNumber()==n);net=via.GetNetname();assert net==pad.GetNetname()
 todo=collections.deque([pad]);seen=set();track_ids=[];found=False
 while todo:
  q=todo.popleft();uid=q.m_Uuid.AsString()
  if uid in seen or q.GetNetname()!=net:continue
  seen.add(uid)
  if uid==u:found=True;break
  if isinstance(q,p.PCB_TRACK):track_ids.append(uid)
  todo.extend(c.GetConnectedPads(q));todo.extend(c.GetConnectedTracks(q))
 z=next(q for q in b.Zones() if q.GetNetname()==net and q.GetLayer()==inner);poly=z.GetFilledPolysList(inner);pt=via.GetPosition()
 inside=poly.Contains(pt);inds=[i for i in range(poly.OutlineCount()) if poly.Outline(i).PointInside(pt)] if inside else []
 peers=[]
 for q in vias:
  if q.GetNetname()!=net or q.m_Uuid.AsString()==u or not q.IsOnLayer(inner):continue
  pos=q.GetPosition()
  if not poly.Contains(pos) or not any(poly.Outline(i).PointInside(pos) for i in inds):continue
  if not c.IsConnectedOnLayer(q,inner):continue
  peers.append({'uuid':q.m_Uuid.AsString(),'xy_mm':[pos.x/1e6,pos.y/1e6],'layer_state':{b.GetLayerName(k):bool(c.IsConnectedOnLayer(q,k)) for k in (q.TopLayer(),q.BottomLayer())}})
 state={b.GetLayerName(k):bool(c.IsConnectedOnLayer(via,k)) for k in layers}
 row={'uuid':u,'net':net,'source_pad':ref+'.'+n,'pad_native_uuid':pad.m_Uuid.AsString(),'pad_to_exact_via_native_graph':found,'all_layer_native_connected':state,'intended_plane_layer':b.GetLayerName(inner),'zone_uuid':z.m_Uuid.AsString(),'point_in_filled_plane':inside,'filled_polygon_indices':inds,'connected_same_polygon_peer_vias_count':len(peers),'peers':peers,'native_track_uuids_traversed':track_ids}
 assert int(via.GetViaType())==int(p.VIATYPE_THROUGH) and found and inside and state[b.GetLayerName(inner)] and len(peers)>0, u; result.append(row);print(u,ref,found,'inner',state[b.GetLayerName(inner)],'filled',inside,'polys',inds,'peers',len(peers),flush=True)
(s/'seven-functional-paths.json').write_text(json.dumps(result,indent=2));print(json.dumps({'board_sha':hashlib.sha256((s/'filled-candidate.kicad_pcb').read_bytes()).hexdigest(),'seven_native_same_net_paths':len(result)}),flush=True);os._exit(0)

