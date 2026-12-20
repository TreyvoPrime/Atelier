shader_type spatial;
render_mode cull_disabled;
uniform vec4 tint:source_color;
uniform float fiber;
uniform float gloss;
varying vec3 p;
void vertex(){p=VERTEX;}
void fragment(){
 vec3 n=faceforward(NORMAL,-VIEW,NORMAL);
 NORMAL=n;
 float edge=pow(1.-abs(dot(n,VIEW)),4.);
 float band=exp(-pow((p.y-2.365+.038*sin(14.*p.x))*46.,2.));
 ALBEDO=tint.rgb*(1.-.17*edge);
 ROUGHNESS=.69-.32*gloss;
 SPECULAR=.2;
 EMISSION=tint.rgb*(.075+fiber*(.21*band+.13*edge));
}
void light(){
 float d=dot(NORMAL,LIGHT);
 float f=.32*smoothstep(-.22,.12,d)+.68*max(0.,d);
 DIFFUSE_LIGHT+=ALBEDO*f*LIGHT_COLOR*ATTENUATION/PI;
 float h=max(0.,dot(normalize(VIEW+LIGHT),NORMAL));
 SPECULAR_LIGHT+=LIGHT_COLOR*ATTENUATION*gloss*.065*pow(h,34.);
}
