"""Geometry preview renderer extracted from the V3 package."""
import numpy as np
from pathlib import Path
import vtk
from vtk.util.numpy_support import numpy_to_vtk,numpy_to_vtkIdTypeArray
R=Path(__file__).resolve().parents[1]
for p in [R/'models',R/'previews']:p.mkdir(exist_ok=True)
def render(scene,path,cam,focus,scale,w=1000,h=750,sky=False,ortho=True):
 ren=vtk.vtkRenderer();ren.SetBackground(*((.68,.77,.83) if sky else (.15,.20,.23)));ren.SetBackground2(*((.88,.86,.73) if sky else (.32,.38,.40)));ren.GradientBackgroundOn();groups={}
 for node in scene.graph.nodes_geometry:
  t,g=scene.graph.get(node);groups.setdefault(g,[]).append(t)
 for g,ts in groups.items():
  q=scene.geometry[g];v=np.asarray(q.vertices);f=np.asarray(q.faces);n=len(v);vv=[];ff=[]
  for i,t in enumerate(ts):vv.append(v@t[:3,:3].T+t[:3,3]);ff.append(f+i*n)
  v=np.vstack(vv);f=np.vstack(ff);p=vtk.vtkPoints();p.SetData(numpy_to_vtk(np.ascontiguousarray(v),deep=True));poly=vtk.vtkPolyData();poly.SetPoints(p);cells=vtk.vtkCellArray();cells.SetCells(len(f),numpy_to_vtkIdTypeArray(np.ascontiguousarray(np.c_[np.full(len(f),3),f].ravel(),dtype=np.int64),deep=True));poly.SetPolys(cells)
  mat=getattr(q.visual,'material',None);img=getattr(mat,'baseColorTexture',None);uv=getattr(q.visual,'uv',None);mapper=vtk.vtkPolyDataMapper();actor=vtk.vtkActor();actor.SetMapper(mapper);prop=actor.GetProperty();prop.SetAmbient(.48);prop.SetDiffuse(.70);prop.SetSpecular(.035);prop.SetInterpolationToFlat()
  if img is not None and uv is not None and len(uv)==n:
   a=numpy_to_vtk(np.ascontiguousarray(np.tile(uv,(len(ts),1)),dtype=np.float32),deep=True);a.SetName('TCoords');poly.GetPointData().SetTCoords(a);im=np.array(img.convert('RGB'))[::-1].copy();data=vtk.vtkImageData();data.SetDimensions(im.shape[1],im.shape[0],1);data.GetPointData().SetScalars(numpy_to_vtk(im.reshape(-1,3),deep=True));tex=vtk.vtkTexture();tex.SetInputData(data);tex.InterpolateOn();tex.RepeatOn();actor.SetTexture(tex);prop.SetColor(1,1,1)
  else:
   col=getattr(mat,'baseColorFactor',None);col=np.array(col if col is not None else [160,150,130,255])[:3];col=col/(255 if np.max(col)>1 else 1);prop.SetColor(*col)
  mapper.SetInputData(poly);ren.AddActor(actor)
 for pos,col,I in [((-1,-1,2),(1,.88,.70),.90),((1,-.4,.9),(.76,.87,1),.40),((.3,1,1.6),(1,.91,.75),.26)]:
  light=vtk.vtkLight();light.SetLightTypeToSceneLight();light.SetPosition(*(np.array(focus)+np.array(pos)*max(scale,3)*4));light.SetFocalPoint(*focus);light.SetColor(*col);light.SetIntensity(I);ren.AddLight(light)
 c=ren.GetActiveCamera();c.SetPosition(*cam);c.SetFocalPoint(*focus);c.SetViewUp(0,0,1)
 if ortho:c.ParallelProjectionOn();c.SetParallelScale(scale)
 else:c.SetViewAngle(53)
 ren.ResetCameraClippingRange();rw=vtk.vtkRenderWindow();rw.SetOffScreenRendering(1);rw.AddRenderer(ren);rw.SetSize(w,h);rw.SetMultiSamples(2);rw.Render();fil=vtk.vtkWindowToImageFilter();fil.SetInput(rw);fil.Update();wr=vtk.vtkJPEGWriter();wr.SetQuality(94);wr.SetFileName(str(path));wr.SetInputConnection(fil.GetOutputPort());wr.Write();rw.Finalize()
