--!nocheck
-- Mirror of the live Studio module ReplicatedStorage.HandRig (High Poly pvp place). Studio is the source of truth;
-- see docs/notes/ExtractionPvP.md, Pass 15 (rig), Pass 19-21 (grip fit), Pass 23 (fingers together).
-- HandRig: puts finger bones into an R15 hand MeshPart at runtime (EditableMesh, no upload).
-- 1. Maps the hand: geodesic distance from the wrist cuff over the mesh surface; the 5 local maxima are the
--    fingertips, and the shortest path back from each tip is that digit's bone line.
-- 2. Pivot points (MCP / PIP / DIP, thumb CMC / MCP / IP) sit at set fractions along each line, centred in the finger.
-- 3. Every vertex is skinned to the nearest digit's segments with smooth weights around each joint.
-- 4. pose(r, off) curls each joint (bisection) until the segment touches a grip cylinder of radius r lying
--    across the palm, then moves the vertices (cached per radius).
-- Palm frame Hf (mesh space): origin on the palm surface, +Y = back of hand, -Z = fingers, cylinder axis = X.
-- Same convention as palmFrom() in GunTestClient, so a grip marker places the hand directly.
local AS=game:GetService("AssetService")
local HandRig={} HandRig.__index=HandRig
local G=0.0625 -- palm gap used by palmFrom (0.05*GS), world units

local function smooth(x) x=math.clamp(x,0,1) return x*x*(3-2*x) end
local function closestOnPath(pts,ds,p)
	local be,bt=math.huge,0
	for k=1,#pts-1 do local a,b=pts[k],pts[k+1] local ab=b-a local L2=ab:Dot(ab)
		local u=L2>1e-9 and math.clamp((p-a):Dot(ab)/L2,0,1) or 0
		local e=(p-(a+ab*u)).Magnitude if e<be then be=e bt=ds[k]+(ds[k+1]-ds[k])*u end end
	return be,bt
end
local function pointAt(pts,ds,d)
	for k=1,#pts-1 do if ds[k+1]>=d then local u=(d-ds[k])/math.max(ds[k+1]-ds[k],1e-6) return pts[k]:Lerp(pts[k+1],math.clamp(u,0,1)) end end
	return pts[#pts]
end

function HandRig.new(src, side)
	local S=side=="R" and "Right" or "Left"
	local em=AS:CreateEditableMeshAsync(Content.fromUri(src.MeshId))
	local vids=em:GetVertices() local n=#vids local idx,P={},{}
	for i,v in vids do idx[v]=i P[i]=em:GetPosition(v) end
	-- weld UV-seam duplicates so the surface is one connected graph
	local key,rep={},{}
	for i,p in P do local k=string.format("%.4f,%.4f,%.4f",p.X,p.Y,p.Z) rep[i]=key[k] or i key[k]=key[k] or i end
	local adj={} for i=1,n do adj[i]={} end
	for _,f in em:GetFaces() do local fv=em:GetFaceVertices(f)
		for a=1,#fv do local x,y=rep[idx[fv[a]]],rep[idx[fv[a%#fv+1]]] if x~=y then local w=(P[x]-P[y]).Magnitude adj[x][y]=w adj[y][x]=w end end end
	local nodes={} for i=1,n do if rep[i]==i then table.insert(nodes,i) end end
	local wa=src:FindFirstChild(S.."WristRigAttachment") local ga=src:FindFirstChild(S.."GripAttachment")
	local W=wa and wa.Position or Vector3.zero local G0=ga and ga.Position or Vector3.zero
	local ax0=(G0-W).Unit
	-- 1. geodesic distance from the wrist cuff (Dijkstra)
	local dist,par,done={},{},{}
	for _,i in nodes do dist[i]=((P[i]-W):Dot(ax0)<0.03) and 0 or math.huge end
	for _=1,#nodes do local b,bd=nil,math.huge
		for _,i in nodes do if not done[i] and dist[i]<bd then b,bd=i,dist[i] end end
		if not b then break end done[b]=true
		for j,w in adj[b] do if bd+w<dist[j] then dist[j]=bd+w par[j]=b end end end
	-- fingertips = local maxima of the distance
	local tips={}
	for _,i in nodes do if dist[i]<math.huge then local ok=true
		for _,j in nodes do if dist[j]>dist[i] and dist[j]<math.huge and (P[j]-P[i]).Magnitude<0.05 then ok=false break end end
		if ok then table.insert(tips,i) end end end
	table.sort(tips,function(a,b) return dist[a]>dist[b] end)
	local pick={} for _,t in tips do local far=true for _,q in pick do if (P[t]-P[q]).Magnitude<0.045 then far=false end end if far then table.insert(pick,t) end if #pick==5 then break end end
	local self=setmetatable({em=em,vids=vids,P=P,rep=rep,W=W,G0=G0,side=side,cache={},digits={},ok=#pick==5},HandRig)
	if #pick<5 then warn("HandRig: found "..#pick.." fingertips") return self end
	-- bone lines
	local lines={}
	for _,t in pick do local pts,ds={},{} local x=t while x do table.insert(pts,1,P[x]) table.insert(ds,1,dist[x]) x=par[x] end table.insert(lines,{pts=pts,ds=ds,tipD=dist[t],tip=P[t]}) end
	table.sort(lines,function(a,b) return a.tipD<b.tipD end) -- shortest = thumb
	local thumb=lines[1] local Dmax=0 for k=2,5 do Dmax=math.max(Dmax,lines[k].tipD) end
	for k,l in lines do
		local tD=l.tipD local J
		if k==1 then J={0.30*tD,0.58*tD,0.80*tD} l.max={math.rad(25),math.rad(40),math.rad(45)} l.thumb=true
		else local m=math.min(0.56*Dmax,tD-0.1) J={m,m+0.45*(tD-m),m+0.75*(tD-m)} l.max={math.rad(90),math.rad(100),math.rad(70)} end
		l.J=J
	end
	-- 3. skin weights: nearest digit line
	local own,tpar={},{}
	for _,i in nodes do local bd,bl,bt=0.06,nil,0
		for _,l in lines do local e,t=closestOnPath(l.pts,l.ds,P[i]) if e<bd and t>l.J[1]-0.04 then bd,bl,bt=e,l,t end end
		if bl then own[i]=bl tpar[i]=bt end end
	-- grow ownership over the surface graph so the far sides of thick fingers are skinned too
	-- (otherwise they stay in the rest pose and stretch into spikes when the finger curls)
	local front={} for i in own do table.insert(front,i) end
	for _=1,8 do local nf={}
		for _,i in front do for j in adj[i] do if not own[j] then local l=own[i]
			local e,t=closestOnPath(l.pts,l.ds,P[j])
			if e<0.12 and t>l.J[1]-0.04 then own[j]=l tpar[j]=t table.insert(nf,j) end end end end
		if #nf==0 then break end front=nf end
	-- 2. pivots centred in the finger cross-section
	for _,l in lines do l.piv={}
		for k=1,4 do local d=k<=3 and l.J[k] or l.tipD-0.012 local c,m=Vector3.zero,0
			for _,i in nodes do if own[i]==l and math.abs(tpar[i]-d)<0.012 then c+=P[i] m+=1 end end
			l.piv[k]=m>0 and c/m or pointAt(l.pts,l.ds,d) end end
	-- palm frame
	local mc=Vector3.zero for k=2,5 do mc+=lines[k].piv[1] end mc/=4
	local A,B=lines[2].piv[1],lines[5].piv[1]
	local N=(A-W):Cross(B-W).Unit
	local E=(mc-W) E=(E-N*E:Dot(N)).Unit
	local tside=thumb.piv[1]-mc
	local want=side=="R" and -1 or 1 -- right hand: thumb on -(N x E)
	if N:Cross(E):Dot(tside)*want<0 then N=-N end
	-- PALM_SURFACE (pass 21): the palm face = 90th-percentile height of the bare palm (no finger or thumb vertices)
	-- between the heel and the knuckles. The old max() caught the thumb base on the left SWAT hand (0.07 too high),
	-- which seated every grip that far off the palm.
	local Am=N:Cross(E).Unit local emc=(mc-G0):Dot(E) local amin,amax=math.huge,-math.huge
	for k=2,5 do local a=(lines[k].piv[1]-G0):Dot(Am) amin=math.min(amin,a) amax=math.max(amax,a) end
	local ns={} for _,i in nodes do if not own[i] then local d=P[i]-G0 local e,a=d:Dot(E),d:Dot(Am)
		if e>emc-0.14 and e<emc-0.02 and a>amin+0.02 and a<amax-0.02 then table.insert(ns,d:Dot(N)) end end end
	local half=0
	if #ns>=10 then table.sort(ns) half=ns[math.floor(#ns*0.9)]
	else for _,i in nodes do local d=P[i]-G0 local lat=d-N*d:Dot(N) if lat.Magnitude<0.035 then half=math.max(half,d:Dot(N)) end end end
	local Sp=G0+N*half
	-- TRIGGER_FINGER: the index is the finger at the thumb's end of the knuckle row
	do local sg=(thumb.tip-mc):Dot(Am)>0 and 1 or -1 local bi,ba=nil,-math.huge
		for k=2,5 do local a=(lines[k].piv[1]-mc):Dot(Am)*sg if a>ba then bi,ba=lines[k],a end end bi.index=true end
	-- FINGER_LEN (pass 21): the glove's fingers are short for its palm (knuckle to tip ~ palm thickness x1.5), so
	-- they can't reach round a rifle grip; stretch each wrapping finger along its own bone line by FINGER_LEN.
	-- Cross-sections slide out along the centreline, so the finger gets longer without getting thicker.
	-- Not the thumb, and not the firing hand's trigger finger (it lies along the frame and would reach the magazine).
	local FL=HandRig.FINGER_LEN or 1
	if FL~=1 then
		local function grows(l) return l and not l.thumb and not (side=="R" and l.index) end
		for i in vids do local r0=rep[i] local l=own[r0]
			if grows(l) then local c=pointAt(l.pts,l.ds,math.max(tpar[r0],l.J[1])) P[i]=P[i]+(c-pointAt(l.pts,l.ds,l.J[1]))*(FL-1) end end
		for _,l in lines do if grows(l) then local p1=l.piv[1] for kk=2,4 do l.piv[kk]=p1+(l.piv[kk]-p1)*FL end end end
	end
	-- FINGERS_TOGETHER (pass 23): the glove's fingers are modelled spread apart, so round a grip they left a finger-wide
	-- gap between each other. A real hand holds a grip with the fingers side by side: pull each wrapping finger
	-- sideways (along the knuckle row, Am) toward the fingers' middle by (1-TOGETHER) of its offset, fading in from
	-- the knuckle so the palm doesn't tear. The pivots move with the finger, so the palm frame below sees the new row.
	local TG=HandRig.TOGETHER or 1
	if TG~=1 then
		local function closes(l) return l and not l.thumb end
		local am,an=0,0 for _,l in lines do if closes(l) then am+=(l.piv[1]-mc):Dot(Am) an+=1 end end am/=math.max(an,1)
		for _,l in lines do if closes(l) then l.dA=Am*((am-(l.piv[1]-mc):Dot(Am))*(1-TG)) end end
		local function wt(l,t) return smooth((t-(l.J[1]-0.04))/0.05) end
		for i in vids do local r0=rep[i] local l=own[r0]
			if closes(l) then P[i]=P[i]+l.dA*wt(l,tpar[r0]) end end
		for _,l in lines do if closes(l) then for kk=1,4 do local d=kk<=3 and l.J[kk] or l.tipD-0.012 l.piv[kk]=l.piv[kk]+l.dA*wt(l,d) end end end
		mc=Vector3.zero for k=2,5 do mc+=lines[k].piv[1] end mc/=4
	end
	self.N,self.E,self.S=N,E,Sp
	-- GRIP_DIAG (pass 21): a grip lies diagonally across the palm, along the knuckle line (index knuckle to pinky
	-- knuckle), not square to the hand, so every finger reaches it at the same depth and they all wrap it.
	-- Hf.XVector = grip axis; Eg = across the grip toward the fingertips (E stays the hand's own axis for the wrist)
	local Ka,Kb do local sg=(thumb.tip-mc):Dot(Am)>0 and 1 or -1 local amx,amn=-math.huge,math.huge
		for k=2,5 do local a=(lines[k].piv[1]-mc):Dot(Am)*sg if a>amx then amx,Ka=a,lines[k].piv[1] end if a<amn then amn,Kb=a,lines[k].piv[1] end end end
	local Kd=Ka-Kb Kd=(Kd-N*Kd:Dot(N)).Unit if Kd:Dot(Am)<0 then Kd=-Kd end
	local yaw=math.clamp(math.atan2(Kd:Dot(E),Kd:Dot(Am))*HandRig.DIAG,-math.rad(40),math.rad(40))
	local Ax=(Am*math.cos(yaw)+E*math.sin(yaw)).Unit
	self.Eg=Ax:Cross(N).Unit self.yaw=yaw
	-- GRIP_CENTRE (pass 21): centre the palm frame along the grip on the fingers that wrap it (the firing hand's
	-- index lies along the frame, so it is left out), not on the palm's middle: else the fingers hang off the grip's end
	local am,an=0,0 for k=2,5 do if not (side=="R" and lines[k].index) then am+=(lines[k].piv[1]-Sp):Dot(Ax) an+=1 end end
	Sp+=Ax*(am/an) self.S=Sp
	self.Hf=CFrame.fromMatrix(Sp,Ax,-N)
	for _,l in lines do l.axis={} for k=1,3 do local dir=(l.piv[k+1]-l.piv[k]).Unit l.axis[k]=dir:Cross(N).Unit end end
	self.lines=lines self.own=own self.tpar=tpar self.nodes=nodes
	self.curl=((lines[3].piv[4]-lines[3].piv[1]):Dot(N))
	return self
end

-- the visible MeshPart driven by this rig
function HandRig:makePart(src, scale)
	local ok,mp=pcall(function() return AS:CreateMeshPartAsync(Content.fromObject(self.em)) end)
	if not ok then warn("HandRig: CreateMeshPartAsync failed: "..tostring(mp)) return nil end
	mp.Name=src.Name mp.Size=src.Size*scale mp.Color=src.Color mp.Material=src.Material mp.TextureID=src.TextureID
	mp.Anchored=true mp.CanCollide=false mp.CanQuery=false mp.CanTouch=false mp.CastShadow=false mp.Massless=true
	for _,c in src:GetChildren() do if c:IsA("SurfaceAppearance") then c:Clone().Parent=mp end end
	self.part=mp self.k=mp.Size.X/src.MeshSize.X
	return mp
end

-- palm frame in part space (scaled), for placing the hand from a palm CFrame
function HandRig:palmLocal() local k=self.k or 1 return CFrame.new(self.Hf.Position*k)*self.Hf.Rotation end
function HandRig:wristLocal() return self.W*(self.k or 1) end

-- GRIP_FIX (pass 19): the grip rests ON the palm pad (centre off+GN from the palm surface, GE along the fingers)
-- instead of a palm-width away, and each joint closes until ANY part of the rest of the digit touches the grip
-- (a real hand closing), not just its own tip. The thumb closes about the grip axis toward the fingers.
HandRig.GN=0.006 HandRig.GE=0.0 HandRig.DIAG=1 HandRig.SEAT=0.3 HandRig.SQUISH=0.01 HandRig.FINGER_LEN=1.3 HandRig.TOGETHER=0.6
local TMAX={math.rad(60),math.rad(60),math.rad(60)}
local IMAX={math.rad(12),math.rad(6),math.rad(4)} -- TRIGGER_FINGER: index laid straight along the frame
-- GRIP_SHAPE (pass 21): the grip's cross-section is a stadium (flat-sided oval), not just a circle: r = half its
-- thickness (palm face to far face), depth = half its length front-to-back along the fingers (nil = round).
-- Real pistol grips are about twice as deep as they are thick, so the palm sits flat on the side and the fingers
-- wrap round the front strap onto the far face.
-- solve the finger joints for a grip whose centre sits off+GN from the palm and ce (world units) along the fingers;
-- returns how far the finger joints and tips sit from the grip surface (0 = every one resting on it)
function HandRig:_solve(r, off, depth, idxOut, ce)
	local k=self.k or 1
	local N,E=self.N,self.Eg or self.E local A=self.Hf.XVector
	local C=self.S+N*((off+HandRig.GN)/k)+E*(ce/k)
	local Rt=r/k+0.016
	local ea=(depth-r)/k
	local function sd(p) local d=p-C local qn=d:Dot(N) local qe=d:Dot(E) qe-=math.clamp(qe,-ea,ea) return math.sqrt(qn*qn+qe*qe) end
	local function pen(p) return sd(p)<Rt end
	-- CURL (pass 21): a finger closes all its joints together. When a segment touches the grip, it and every joint
	-- before it stop; the joints past it keep closing until their own segments touch, so the finger wraps round the
	-- grip segment by segment instead of stopping straight with only the tip on it.
	local function chain(l,ang)
		local Tc=CFrame.identity local T={}
		for j=1,3 do local pv=Tc*l.piv[j] local ax=Tc:VectorToWorldSpace(l.axis[j])
			Tc=CFrame.new(pv)*CFrame.fromAxisAngle(ax,ang[j])*CFrame.new(-pv)*Tc T[j]=Tc end
		return T
	end
	local function firstHit(l,T,from)
		for q=from,3 do local a,b=T[q]*l.piv[q],T[q]*l.piv[q+1] for s=1,4 do if pen(a:Lerp(b,s/4)) then return q end end end
		return nil
	end
	-- WRAP (pass 21): the grip outline pushed out by the finger's thickness, walked from the palm face round the
	-- front strap, along the far face and round the back. Each finger joint is aimed at the point of that outline one
	-- segment-length further on, so knuckle->PIP, PIP->DIP and DIP->tip all lie on the grip (within joint limits).
	-- The rest mesh is already half-curled, so contact-stopping alone left the middle segments inside the grip.
	-- WRAP (pass 21): each finger's three joints are searched together (coarse grid, then finer steps) for the
	-- pose whose segments lie ON the grip surface, pushed out by that finger's own measured thickness, without any
	-- part sinking into it. Contact-stopping one joint at a time left the middle segments inside the grip, because
	-- the rest mesh is already half-curled.
	local Rg=r/k
	-- PALM_SEAT (pass 21): rest the grip on the real palm vertices (not an estimated plane): shift it along the palm
	-- normal until no palm vertex (one no finger owns) sits inside it, plus the GN skin gap
	do local req={} local g=HandRig.GN/k
		-- only the strip of palm under the wrapping fingers: the thumb's pad beside the grip must not lift it
		local la,lb=math.huge,-math.huge for _,l in self.lines do if not l.thumb then local a=(l.piv[1]-C):Dot(A) la=math.min(la,a) lb=math.max(lb,a) end end
		la-=0.02 lb+=0.02
		for _,i in self.nodes do local d=self.P[i]-C local la_=d:Dot(A) if not self.own[i] and la_>la and la_<lb then local qe=d:Dot(E) qe-=math.clamp(qe,-ea,ea)
			local R2=Rg+g if math.abs(qe)<R2 then table.insert(req,d:Dot(N)+math.sqrt(R2*R2-qe*qe)) end end end
		table.sort(req) local dn=#req>0 and req[math.max(1,math.floor(#req*0.97))] or 0
		dn-=HandRig.SQUISH/k -- the palm pad gives a little under the grip, like a real one
		C+=N*dn self.lastDN=dn*k
	end
	local function fingerRad(l)
		if l.rad then return l.rad end
		local ds={} local a,b=l.piv[1],l.piv[2] local ab=b-a
		for _,i in self.nodes do if self.own[i]==l then local t=self.tpar[i] if t>l.J[1] and t<l.J[2] then
			local u=math.clamp((self.P[i]-a):Dot(ab)/ab:Dot(ab),0,1) table.insert(ds,(self.P[i]-(a+ab*u)).Magnitude) end end end
		table.sort(ds) l.rad=math.clamp(#ds>4 and ds[math.floor(#ds*0.35)+1] or 0.03,0.02,0.045) return l.rad
	end
	local function fcost(l,ang,Rc)
		local T=chain(l,ang) local c=0
		for q=1,3 do local a,b=T[q]*l.piv[q],T[q]*l.piv[q+1]
			for s=(q==1 and 2 or 1),4 do local d=sd(a:Lerp(b,s/4))-Rc
				if d<0 then c+=200*d*d elseif q>1 or s>2 then c+=d*d end end end
		local tp=T[3]*l.piv[4]-C local qn=tp:Dot(N) if qn<Rg then c+=3*(Rg-qn)^2 end -- wrap: tip round onto the far face
		return c,T
	end
	local resid=0
	for _,l in self.lines do if not l.thumb then
		local mx=(idxOut and l.index and IMAX) or l.max
		local Rc=Rg+fingerRad(l)
		local lo={0,math.rad(-10),math.rad(-10)}
		local best,bc={0,0,0},math.huge
		local st=math.rad(10)
		for a1=lo[1],mx[1]+1e-6,st do for a2=lo[2],mx[2]+1e-6,st do for a3=lo[3],mx[3]+1e-6,st do
			local c=fcost(l,{a1,a2,a3},Rc) if c<bc then bc,best=c,{a1,a2,a3} end end end end
		for _,s in {math.rad(5),math.rad(2.5),math.rad(1.2)} do for _=1,3 do local moved=false
			for j=1,3 do for _,dd in {-s,s} do local t={best[1],best[2],best[3]} t[j]=math.clamp(t[j]+dd,lo[j],mx[j])
				local c=fcost(l,t,Rc) if c<bc then bc,best,moved=c,t,true end end end
			if not moved then break end end end
		local _,T=fcost(l,best,Rc) l.T=T l.ang=best
		if not (idxOut and l.index) then resid+=bc end
	end end
	for _,l in self.lines do if l.thumb then local Tc=CFrame.identity l.T={}
			local mx=TMAX
			for j=1,3 do local pv=Tc*l.piv[j] local ax
				if l.thumb then
					local tip=Tc*l.piv[4] local tst=CFrame.new(pv)*CFrame.fromAxisAngle(A,0.1)*CFrame.new(-pv)
					ax=((tst*tip)-tip):Dot(E)<0 and -A or A
				else ax=Tc:VectorToWorldSpace(l.axis[j]) end
				local pts={} for q=j,3 do local a,b=Tc*l.piv[q],Tc*l.piv[q+1] for s=1,4 do table.insert(pts,a:Lerp(b,s/4)) end end
				local function rot(a) return CFrame.new(pv)*CFrame.fromAxisAngle(ax,a)*CFrame.new(-pv) end
				local function hits(a) local R=rot(a) for _,p in pts do if pen(R*p) then return true end end return false end
				local th=0
				if not hits(0) then
					local step=math.rad(3) local a=0
					while a+step<=mx[j] and not hits(a+step) do a+=step end
					if a+step>mx[j] and not hits(mx[j]) then a=mx[j] else
						local lo,hi=a,math.min(a+step,mx[j]) for _=1,8 do local m=(lo+hi)/2 if hits(m) then hi=m else lo=m end end a=lo end
					th=a
				end
				Tc=rot(th)*Tc l.T[j]=Tc end end end
	return resid
end

-- GRIP_SEAT: how far ahead of the palm centre (along the fingers, world units) the grip has to sit so the knuckles
-- line up with its front and every finger wraps it: searched once per grip shape and cached
function HandRig:gripE(r, off, depth)
	if not self.ok then return 0,0 end
	off=off or r depth=math.max(depth or r,r)
	local key=math.floor(r*400+0.5)..":"..math.floor(off*400+0.5)..":"..math.floor(depth*400+0.5)
	self.geCache=self.geCache or {}
	if self.geCache[key] then return self.geCache[key][1],self.geCache[key][2] end
	-- KNUCKLE_SEAT (pass 21): the grip's front strap sits at the knuckle line (the wrapping fingers' mean knuckle,
	-- less HandRig.SEAT x their thickness), so the fingers rise straight up the strap and round onto the far face
	-- instead of curling into a fist in front of it; the search only fine-tunes within a short window of that
	local k=self.k or 1 local E=self.Eg or self.E local Rg,ea=r/k,(depth-r)/k
	local mq,mr,n=0,0,0 for _,l in self.lines do if not l.thumb and not (self.side=="R" and l.index) then mq+=(l.piv[1]-self.S):Dot(E) mr+=(l.rad or 0.03) n+=1 end end
	mq/=n mr/=n
	local ceA=(mq-(ea+Rg+mr*HandRig.SEAT))*k
	local best,bc=ceA,self:_solve(r,off,depth,false,ceA)
	for _,st in {0.01,0.005} do local b0=best for _,d in {-st,st} do local s=self:_solve(r,off,depth,false,b0+d) if s<bc then bc,best=s,b0+d end end end
	self:_solve(r,off,depth,false,best) local dn=self.lastDN or 0
	self.geCache[key]={best,dn} self.geScore=bc
	return best,dn -- dn: extra palm-normal offset (world units) found by PALM_SEAT
end

function HandRig:pose(r, off, idxOut, depth)
	if not self.ok then return end
	off=off or r depth=math.max(depth or r,r)
	local key=math.floor(r*200+0.5)..":"..math.floor(off*200+0.5)..":"..math.floor(depth*200+0.5)..(idxOut and "i" or "")
	if self.cur==key then return end
	local out=self.cache[key]
	if not out then
		self:_solve(r,off,depth,idxOut,self:gripE(r,off,depth))
		out={}
		for i,v in self.vids do local r0=self.rep[i] local p=self.P[i] local l=self.own[r0]
			if l then local t=self.tpar[r0] local q=p
				for j=1,3 do local w=smooth((t-l.J[j]+0.015)/0.03) if w>0 then q=q:Lerp(l.T[j]*p,w) end end
				out[i]=q else out[i]=p end end
		self.cache[key]=out
	end
	for i,v in self.vids do self.em:SetPosition(v,out[i]) end
	self.cur=key
end

-- debug: pivot markers in world space for a part placed at cf
function HandRig:debugPivots(parent, cf)
	local k=self.k or 1
	local cols={Color3.new(1,0,0),Color3.new(1,0.6,0),Color3.new(1,1,0),Color3.new(0,1,0),Color3.new(0,0.6,1)}
	for d,l in self.lines do for j=1,4 do local s=Instance.new("Part") s.Size=Vector3.one*0.012*k s.Material=Enum.Material.Neon s.Color=cols[d] s.Anchored=true s.CanCollide=false
		s.CFrame=CFrame.new(cf*(l.piv[j]*k)) s.Parent=parent end end
end

return HandRig
