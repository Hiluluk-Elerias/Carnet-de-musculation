import sys; sys.path.insert(0,'..'); sys.path.insert(0,'.')
from rendu import *; from tete import *
Z=np.load(sys.argv[1]); V=Z['V'].astype(float); Q=Z['Q']; os_=[str(x) for x in Z['os']]; wt=Z['W'][:,[i for i,o in enumerate(os_) if o.startswith('head')]].astype(float).sum(1)
rng=np.random.default_rng(4); eL,eR=Z['oeilL'],Z['oeilR']; cL=(eL.min(0)+eL.max(0))/2; cR=(eR.min(0)+eR.max(0))/2; ray=(eL[:,2].max()-eL[:,2].min())/2
def cheveux(C,r,m):
    h=bpy.data.hair_curves.new('h'); n,k,_=C.shape; h.add_curves([k]*n); h.attributes['position'].data.foreach_set('vector',C.astype(np.float32).ravel())
    a=h.attributes.get('radius') or h.attributes.new('radius','FLOAT','POINT'); a.data.foreach_set('value',(r[:,None]*np.linspace(1,.35,k)[None]).astype(np.float32).ravel())
    o=bpy.data.objects.new('h',h); bpy.context.scene.collection.objects.link(o); h.materials.append(m); return o
def oeil(c,ray,R=np.eye(3)):
    """Globe oculaire : blanc, iris, pupille, selon l'angle avec l'axe du regard."""
    bpy.ops.mesh.primitive_uv_sphere_add(radius=ray,location=c,segments=64,ring_count=48); o=bpy.context.object
    for g in o.data.polygons: g.use_smooth=True
    v=np.empty(len(o.data.vertices)*3); o.data.vertices.foreach_get('co',v); v=v.reshape(-1,3)/ray; a=np.degrees(np.arccos(np.clip(v@(R@np.array([0,-1.,-.03])),-1,1)))
    t=o.data.attributes.new('ang','FLOAT','POINT'); t.data.foreach_set('value',a.astype(np.float32)); m=mat('oeil','#e8e8e8',.12); nt=m.node_tree; x=nt.nodes.new('ShaderNodeAttribute'); x.attribute_name='ang'
    rp=nt.nodes.new('ShaderNodeValToRGB'); dv=nt.nodes.new('ShaderNodeMath'); dv.operation='DIVIDE'; dv.inputs[1].default_value=90; nt.links.new(x.outputs['Fac'],dv.inputs[0]); nt.links.new(dv.outputs[0],rp.inputs[0]); e=rp.color_ramp.elements
    e[0].position=.0; e[0].color=(.005,.005,.005,1); e[1].position=.42; e[1].color=(.80,.80,.80,1)
    for p,c_ in ((.155,.005),(.175,.10),(.33,.16),(.375,.02)): q=e.new(p); q.color=(c_,c_,c_,1)
    nt.links.new(rp.outputs[0],nt.nodes['Principled BSDF'].inputs['Base Color']); o.data.materials.append(m)
if __name__=='__main__':
    C,r=meches(V,Q,wt,rng); S,rs=sourcils(V,Q,rng,cL[0],cL[2])
    from PIL import Image; ims=[]
    for az in (0,42,90):
        sc=scene(460,560,20); sc.world.node_tree.nodes['Background'].inputs[1].default_value=.32
        maille('c',V,Q,mat('p','#f0f0f0',.65,spec=.2)); mh=mat('ch','#3c3c3e',.45); cheveux(C,r,mh); cheveux(S,rs,mat('so','#38383a',.6)); oeil(cL,ray); oeil(cR,ray)
        a=np.radians(az-48); lampe((4*np.sin(a),-4*np.cos(a),4.),(0,0,1.6),130,1.3); a=np.radians(az+80); lampe((4*np.sin(a),-4*np.cos(a),2.2),(0,0,1.6),20,2.)
        camera((0,-.05,1.66),az,3,.36); rendre('vt.png'); i=Image.open('vt.png'); b=Image.new('RGB',i.size,'white'); b.paste(i,(0,0),i); ims.append(b)
    W=Image.new('RGB',(460*3,560)); [W.paste(i,(460*k,0)) for k,i in enumerate(ims)]; W.save(sys.argv[2])
