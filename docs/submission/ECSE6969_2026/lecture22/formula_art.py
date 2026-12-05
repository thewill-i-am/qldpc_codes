"""Render the oral's math with actual LaTeX, preserving slide anchors and colors."""
from pathlib import Path
from tempfile import TemporaryDirectory
import shutil, subprocess
import pymupdf
from PIL import Image
from visual import text_width

MATH={
 'Nominal Maxwell matrix in fF':r'\left[\begin{smallmatrix}583.561&-1.031&-0.241&-0.068\\-1.031&583.558&-0.068&-0.241\\-0.241&-0.068&583.559&-1.031\\-0.068&-0.241&-1.031&583.561\end{smallmatrix}\right]\,\mathrm{fF}',
 'Charging energy from inverse capacitance':r'H_C=\frac{(2e)^2}{2}\,\mathbf n^{\mathsf T}C^{-1}\mathbf n',
 'Add Josephson and drive terms':r'H(t)=H_C-\sum_i E_{J,i}(\Phi_i(t))\cos\varphi_i+H_{\rm drive}(t)',
 'A: |0⟩':r'\text{A: }\ket{0}', 'MZ':r'M_Z', 'm':r'm',
 '● control    ⊕ target    MZ ancilla readout':r'\bullet\ \text{control}\qquad\oplus\ \text{target}\qquad M_Z\ \text{ancilla readout}',
 '|10⟩|0⟩  →  |10⟩|1⟩':r'\ket{10}\ket{0}\;\longrightarrow\;\ket{10}\ket{1}',
 'm = 1 ⊕ 0 = 1':r'm=1\oplus0=1',
 '|Φ⁺⟩|0⟩  →  |Φ⁺⟩|0⟩':r'\ket{\Phi^+}\ket{0}\;\longrightarrow\;\ket{\Phi^+}\ket{0}',
 '|Φ⁺⟩ = (|00⟩ + |11⟩) / √2;  m = 0':r'\ket{\Phi^+}=\frac{\ket{00}+\ket{11}}{\sqrt{2}},\qquad m=0',
 'Patterned plane at z = 0':r'\text{Patterned plane at }z=0',
 'V = 19.40954 V':r'V=19.40954\,\mathrm{V}',
 'q = CV    ·    U = ½ VᵀCV':r'\mathbf{q}=C\mathbf{V},\qquad U=\tfrac{1}{2}\mathbf{V}^{\mathsf T}C\mathbf{V}',
 'Solve 1:  C₁₁ = 2U₁ / V₁² = 583.5606 fF':r'\text{Solve 1:}\quad C_{11}=\frac{2U_1}{V_1^2}=583.5606\,\mathrm{fF}',
 'D4–D5 charge coefficient in H/h (MHz)':r'\text{D4–D5 charge coefficient in }H/h\ \text{(MHz)}',
 'X0→D4   ·   X1→D5':r'\mathrm{X0}\to\mathrm{D4}\qquad\mathrm{X1}\to\mathrm{D5}',
 'Coupling multiplier: 0 = cross terms off; 1 = nominal strength':r'\text{Coupling multiplier: }0=\text{cross terms off};\quad 1=\text{nominal strength}',
 'Cross-pair coefficient a (dimensionless)':r'\text{Cross-pair coefficient }a\ \text{(dimensionless)}',
 'Each square = 1% probability. Only orange outcomes flip the parity.':r'\text{Each square}=1\%\text{ probability. Only orange outcomes flip the parity.}',
 'At nominal strength: full − matched = +0.00142 pp (X), −0.03242 pp (Z).':r'\text{At nominal strength: }\;p_{\rm full}-p_{\rm matched}=+0.00142\ \text{pp }(X),\;-0.03242\ \text{pp }(Z).',
 'Maximum same-gap full/off ratio: original 1.01943×; retuned 1.00235×.':r'\text{Maximum same-gap }p_{\rm full}/p_{\rm off}:\quad\text{original }1.01943\times;\quad\text{retuned }1.00235\times.',
}

def typeset(slides, dest):
    dest.mkdir(exist_ok=True); matches=[]
    for i,slide in enumerate(slides,1):
        for pos,(kind,args) in enumerate(slide.scene.ops):
            if kind=='text' and args[2] in MATH: matches.append((i,slide,pos,args))
    assert set(MATH)=={args[2] for _,_,_,args in matches}
    doc=r'''\documentclass{article}
\usepackage[paperwidth=28in,paperheight=2in,margin=.25in]{geometry}
\usepackage{amsmath,xcolor}
\pagestyle{empty}\setlength{\parindent}{0pt}
\newcommand{\ket}[1]{\lvert #1\rangle}
\begin{document}
'''
    for _,_,_,(_,_,label,_,color,_,_) in matches:
        doc+=r'\fontsize{10}{13}\selectfont\color[HTML]{'+color[1:]+'}'+r'$\displaystyle '+MATH[label]+r'$\newpage'+'\n'
    src=dest/'formulas.tex';src.write_text(doc+r'\end{document}')
    with TemporaryDirectory() as tmp:
        exe=shutil.which('tectonic') or str(Path.home()/'.local/bin/tectonic');subprocess.run([exe,'--only-cached','--untrusted','--outdir',tmp,str(src)],check=True)
        with pymupdf.open(Path(tmp)/'formulas.pdf') as pdf:
            assert len(pdf)==len(matches)
            for j,(i,slide,pos,(x,y,label,size,_,bold,align)) in enumerate(matches):
                page=pdf[j]; rect=pymupdf.Rect()
                for block in page.get_text('blocks'): rect |= pymupdf.Rect(block[:4])
                clip=rect+(-15,-15,15,15)
                pix=page.get_pixmap(matrix=pymupdf.Matrix(12,12),clip=clip,alpha=True); img=Image.frombytes('RGBA',(pix.width,pix.height),pix.samples); img=img.crop(img.getchannel('A').getbbox());path=dest/f'slide-{i:02d}-{j+1:02d}.png'; img.save(path)
                factor=min(size/(20*6),max(18,text_width(label,size,bold)*1.06)/img.width);w,h=img.width*factor,img.height*factor
                left=x-({'left':0,'center':.5,'right':1}[align])*w
                slide.scene.ops[pos]=('image',(left,y+(size*1.25-h)/2,w,h,path.resolve()))
    return len(matches)
