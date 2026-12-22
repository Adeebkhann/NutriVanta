import json,wave,glob,subprocess,sys
S='.'; marks=json.load(open('vo/marks.json')); dur=json.load(open('vo/dur.json')); D=float(sys.argv[1]); src=glob.glob('vid7/*.webm')[0]
FF=glob.glob('ff/imageio_ffmpeg/binaries/*.exe')[0]
segs=[]  # (start,end,speed)
newmark=[]; t=0.0
for i,m in enumerate(marks):
    nxt = marks[i+1] if i+1<len(marks) else D
    normal_end=min(m+dur[i]+0.3,nxt)
    newmark.append(t)
    segs.append((m,normal_end,1.0)); t+=normal_end-m
    if nxt-normal_end>1.2:
        segs.append((normal_end,nxt,4.0)); t+=(nxt-normal_end)/4
    elif nxt-normal_end>0:
        segs.append((normal_end,nxt,1.0)); t+=nxt-normal_end
total=t; print('new length',round(total,1))
if marks[0]>0.1: segs.insert(0,(0,marks[0],1.0)); newmark=[x+marks[0] for x in newmark]; total+=marks[0]
# audio timeline
rate=22050; buf=bytearray(b'\0\0'*int(rate*(total+1)))
for i in range(len(marks)):
    w=wave.open(f'vo/l{i}.wav'); assert w.getframerate()==rate
    d=w.readframes(w.getnframes()); off=int(newmark[i]*rate)*2; buf[off:off+len(d)]=d
o=wave.open('vo/timeline.wav','wb'); o.setnchannels(1); o.setsampwidth(2); o.setframerate(rate); o.writeframes(bytes(buf)); o.close()
fc=''.join(f"[0:v]trim=start={a:.3f}:end={b:.3f},setpts=(PTS-STARTPTS)/{sp}[v{k}];" for k,(a,b,sp) in enumerate(segs))
fc+=''.join(f"[v{k}]" for k in range(len(segs)))+f"concat=n={len(segs)}:v=1:a=0[v]"
subprocess.run([FF,'-y','-i',src,'-i','vo/timeline.wav','-filter_complex',fc,'-map','[v]','-map','1:a','-r','25','-c:v','libx264','-pix_fmt','yuv420p','-crf','24','-preset','medium','-c:a','aac','-b:a','128k','-shortest','out.mp4'],check=True,capture_output=True)
print('ok')
