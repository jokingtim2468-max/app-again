--!nocheck
-- Mirror of the live Studio module ReplicatedStorage.HandRig (High Poly pvp place). Studio is the source of truth;
-- see docs/notes/ExtractionPvP.md, Pass 15.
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
	-- TRIGGER_FINGER: the index is the finger whose knuckle sits nearest the thumb's base
	do local bi,bd2=nil,math.huge for k=2,5 do local d=(lines[k].piv[1]-thumb.piv[1]).Magnitude if d<bd2 then bi,bd2=lines[k],d end end bi.index=true end
	-- palm frame
	local mc=Vector3.zero for k=2,5 do mc+=lines[k].piv[1] end mc/=4
	local A,B=lines[2].piv[1],lines[5].piv[1]
	local N=(A-W):Cross(B-W).Unit
	local E=(mc-W) E=(E-N*E:Dot(N)).Unit
	local tside=thumb.piv[1]-mc
	local want=side=="R" and -1 or 1 -- right hand: thumb on -(N x E)
	if N:Cross(E):Dot(tside)*want<0 then N=-N end
	local half=0 for _,i in nodes do local d=P[i]-G0 local lat=d-N*d:Dot(N) if lat.Magnitude<0.035 then half=math.max(half,d:Dot(N)) end end
	local Sp=G0+N*half
	self.N,self.E,self.S=N,E,Sp
	self.Hf=CFrame.fromMatrix(Sp,N:Cross(E).Unit,-N)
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
HandRig.GN=0.006 HandRig.GE=0.0
local TMAX={math.rad(60),math.rad(60),math.rad(60)}
local IMAX={math.rad(12),math.rad(6),math.rad(4)} -- TRIGGER_FINGER: index laid straight along the frame
function HandRig:pose(r, off, idxOut)
	if not self.ok then return end
	local k=self.k or 1
	local key=math.floor(r*200+0.5)..":"..math.floor((off or r)*200+0.5)..(idxOut and "i" or "")
	if self.cur==key then return end
	local out=self.cache[key]
	if not out then
		local N,E=self.N,self.E local A=self.Hf.XVector
		local C=self.S+N*(((off or r)+HandRig.GN)/k)+E*(HandRig.GE/k)
		local Rt=r/k+0.016
		local function pen(p) local d=p-C local q=d-A*d:Dot(A) return q.Magnitude<Rt end
		for _,l in self.lines do local Tc=CFrame.identity l.T={}
			local mx=l.thumb and TMAX or (idxOut and l.index and IMAX) or l.max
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
				Tc=rot(th)*Tc l.T[j]=Tc end end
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
