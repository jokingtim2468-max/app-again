--!nocheck
-- Mirror of the live Studio module ReplicatedStorage.Sleeve (High Poly pvp place). Studio is the source of truth;
-- see docs/notes/ExtractionPvP.md, Passes 22-24.
-- Sleeve: a quarter-zip pullover's long sleeve for a viewmodel arm, built at runtime (EditableMesh + EditableImage,
-- nothing uploaded). Two rigid MeshParts:
--   cuff: a ribbed knit band that hugs the wrist. Its inside is the hand mesh's own measured wrist cross-section,
--         so it grips the wrist instead of floating round it; it rides on the hand (moves with the wrist).
--   body: the sleeve from the cuff to the elbow: bunched folds just above the cuff, then the forearm, widening to
--         the elbow; its first ring tucks over the top of the cuff so a bent wrist doesn't open a gap.
-- Faceted (12 flat sides, flat shading), no round shapes. The fabric texture is a real crease map (Poly Haven
-- "Denim Fabric", CC0, in ReplicatedStorage.FabricWrinkle) recoloured to charcoal, with its creases' light and shade
-- baked in (a game script can't set a runtime normal map).
local AS=game:GetService("AssetService")
local Sleeve={} Sleeve.__index=Sleeve
local SIDES=12
Sleeve.BODY=Color3.fromRGB(34,35,38) -- near-black fleece (pass 24: was 58,61,66 charcoal)
Sleeve.CUFF=Color3.fromRGB(26,27,30) -- rib knit, a shade darker (pass 24: was 46,48,53)
Sleeve.CUFF_LEN=0.11 -- studs
Sleeve.WALL=0.012 -- cuff thickness, studs
Sleeve.GRIP=0.002 -- cuff inside = wrist + this (snug)
Sleeve.FRONT=0.0 -- cuff's front edge sits this far (hand mesh units) past the wrist joint (pass 23: was 0.025, over
-- the hand's base; shortened so the cuff ends at the wrist)
Sleeve.MEASURE=0.037 -- the wrist cross-section is measured on the hand from the wrist joint to this far along it
Sleeve.PAST_ELBOW=0.7 -- studs the sleeve runs on past the elbow (toward the upper arm), so its end leaves the screen

-- textures: built once, shared by every sleeve
local tex
local function img(w,h) local ok,im=pcall(function() return AS:CreateEditableImage({Size=Vector2.new(w,h)}) end) return ok and im or nil end
local function buildTex()
	if tex then return tex end
	tex={}
	local data=require(script.Parent:WaitForChild("FabricWrinkle"))
	local A="ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/"
	local val={} for i=1,64 do val[string.byte(A,i)]=i-1 end
	local N=128
	local h=table.create(N*N)
	for i=1,N*N do h[i]=val[string.byte(data,i)]/63 end
	local function at(t,x,y) return t[(y%N)*N+(x%N)+1] end
	-- two box blurs: smooths the 6-bit steps so the derived normals have no banding
	for _=1,2 do local b=table.create(N*N)
		for y=0,N-1 do for x=0,N-1 do
			b[y*N+x+1]=(at(h,x,y)*4+at(h,x-1,y)+at(h,x+1,y)+at(h,x,y-1)+at(h,x,y+1))/8 end end
		h=b end
	local base=Sleeve.BODY
	local cb=buffer.create(N*N*4)
	-- LIT_CREASES: a game script can't give a SurfaceAppearance a runtime normal map (needs Plugin capability), so the
	-- creases' light and shade are baked into the colour: crease normals from the height map, lit from the upper left,
	-- times a little occlusion in the folds, plus a fine weave speckle
	local S=3.2 local lx,ly,lz=-0.45,0.55,0.70 local lm=math.sqrt(lx*lx+ly*ly+lz*lz) lx,ly,lz=lx/lm,ly/lm,lz/lm
	for y=0,N-1 do for x=0,N-1 do
		local i=(y*N+x)*4 local v=at(h,x,y)
		local dx=(at(h,x+1,y)-at(h,x-1,y))*0.5*S local dy=(at(h,x,y+1)-at(h,x,y-1))*0.5*S
		local nx,ny,nz=-dx,dy,1 local m=math.sqrt(nx*nx+ny*ny+nz*nz) nx,ny,nz=nx/m,ny/m,nz/m
		local lit=math.max(0,nx*lx+ny*ly+nz*lz)/lz
		local n=(bit32.bxor(x*73856093,y*19349663)%997)/997
		local sh=(0.45+0.55*lit)*(0.82+0.30*v)*(0.95+0.10*n)
		buffer.writeu8(cb,i,math.clamp(base.R*255*sh,0,255)) buffer.writeu8(cb,i+1,math.clamp(base.G*255*sh,0,255))
		buffer.writeu8(cb,i+2,math.clamp(base.B*255*sh,0,255)) buffer.writeu8(cb,i+3,255)
	end end
	local c=img(N,N)
	if c then c:WritePixelsBuffer(Vector2.zero,Vector2.new(N,N),cb) tex.bodyC=Content.fromObject(c) end
	-- rib knit for the cuff: ribs run along the arm, 4 px each, triangular (faceted) profile
	local W,H=64,8
	local rc=buffer.create(W*H*4)
	local prof={0,0.5,1,0.5}
	local cuff=Sleeve.CUFF
	for y=0,H-1 do for x=0,W-1 do
		local i=(y*W+x)*4 local v=prof[x%4+1]
		-- lit from one side like the body: the rib's left slope bright, right slope dark
		local slope=prof[(x+1)%4+1]-prof[(x-1)%4+1]
		local sh=(0.62+0.30*v)*(1-0.22*slope)
		buffer.writeu8(rc,i,math.clamp(cuff.R*255*sh,0,255)) buffer.writeu8(rc,i+1,math.clamp(cuff.G*255*sh,0,255))
		buffer.writeu8(rc,i+2,math.clamp(cuff.B*255*sh,0,255)) buffer.writeu8(rc,i+3,255)
	end end
	local c2=img(W,H)
	if c2 then c2:WritePixelsBuffer(Vector2.zero,Vector2.new(W,H),rc) tex.cuffC=Content.fromObject(c2) end
	return tex
end

-- a faceted tube: rings = {{z, a, b, fold, phi}}, a/b = half-axes (local X/Y); fold pushes the facets near angle phi
-- out by that fraction (a bunched crease). Every quad has its own 4 vertices and an explicit normal: flat shading.
-- inward=true flips the faces to point into the tube (the cuff's inside lip).
local function tube(em,rings,uS,vS,uOff,inward)
	local function pt(r,j)
		local th=(j%SIDES)/SIDES*2*math.pi
		local m=1+(r[4] or 0)*math.max(0,math.cos(th-(r[5] or 0)))
		return Vector3.new(r[2]*math.cos(th)*m,r[3]*math.sin(th)*m,r[1])
	end
	for i=1,#rings-1 do local r0,r1=rings[i],rings[i+1]
		for j=0,SIDES-1 do
			local p00,p01,p11,p10=pt(r0,j),pt(r0,j+1),pt(r1,j+1),pt(r1,j)
			local n=(p01-p00):Cross(p11-p00) if n.Magnitude<1e-9 then n=(p11-p00):Cross(p10-p00) end n=n.Unit
			if inward then n=-n end
			local v={em:AddVertex(p00),em:AddVertex(p01),em:AddVertex(p11),em:AddVertex(p10)}
			local u0,u1=uOff+j/SIDES*uS,uOff+(j+1)/SIDES*uS
			local t={em:AddUV(Vector2.new(u0,r0[1]*vS)),em:AddUV(Vector2.new(u1,r0[1]*vS)),em:AddUV(Vector2.new(u1,r1[1]*vS)),em:AddUV(Vector2.new(u0,r1[1]*vS))}
			local nid=em:AddNormal(n)
			-- Roblox draws the side the vertices run counter-clockwise round, as seen by the viewer (tested with two
			-- triangles in front of the camera): 1,2,3 / 1,3,4 face out of the tube
			local tris=inward and {{1,3,2},{1,4,3}} or {{1,2,3},{1,3,4}}
			for _,tr in tris do local f=em:AddTriangle(v[tr[1]],v[tr[2]],v[tr[3]])
				em:SetFaceUVs(f,{t[tr[1]],t[tr[2]],t[tr[3]]}) em:SetFaceNormals(f,{nid,nid,nid}) end
		end
	end
end

local function makePart(em,name,color,c,parent)
	local ok,mp=pcall(function() return AS:CreateMeshPartAsync(Content.fromObject(em)) end)
	if not ok then warn("Sleeve: CreateMeshPartAsync failed: "..tostring(mp)) return nil end
	mp.Name=name mp.Anchored=true mp.CanCollide=false mp.CanQuery=false mp.CanTouch=false mp.CastShadow=false mp.Massless=true
	mp.Color=color mp.Material=Enum.Material.Fabric
	if c then pcall(function() mp.TextureContent=c end) end
	mp.Parent=parent
	return mp
end

-- rig: a HandRig of the hand this sleeve's cuff grips; k = its part's scale (rig.k); len0 = expected cuff->elbow length
function Sleeve.new(rig,parent,len0)
	local self=setmetatable({rig=rig},Sleeve)
	local k=rig.k or 1
	local N,E=rig.N,rig.E local Am=N:Cross(E).Unit
	self.Am,self.N,self.E=Am,N,E
	-- the wrist's cross-section: hand vertices from the wrist joint to just past the cuff's front edge (mesh units)
	local as,ns={},{}
	for _,p in rig.P do local d=p-rig.W local e=d:Dot(E) if e>=0 and e<=Sleeve.MEASURE then table.insert(as,d:Dot(Am)) table.insert(ns,d:Dot(N)) end end
	table.sort(as) table.sort(ns)
	local function pc(t,f) return #t>0 and t[math.clamp(math.floor(#t*f)+1,1,#t)] or 0 end
	local a0,a1,n0,n1=pc(as,0.06),pc(as,0.94),pc(ns,0.06),pc(ns,0.94)
	if #as<8 then a0,a1,n0,n1=-0.13,0.13,-0.09,0.09 end
	self.front=rig.W+E*Sleeve.FRONT+Am*((a0+a1)/2)+N*((n0+n1)/2) -- cuff front centre, hand mesh space
	local ia,ib=(a1-a0)/2*k+Sleeve.GRIP,(n1-n0)/2*k+Sleeve.GRIP -- cuff inside half-axes, studs
	local oa,ob=ia+Sleeve.WALL,ib+Sleeve.WALL
	self.ia,self.ib,self.oa,self.ob=ia,ib,oa,ob
	local t=buildTex()
	-- cuff: centred on its middle; z=-L/2 is the front (hand end), +z runs toward the elbow
	local L=Sleeve.CUFF_LEN local h=L/2
	local cem=AS:CreateEditableMesh({})
	tube(cem,{{-h,oa*0.94,ob*0.94},{-h+0.012,oa,ob},{h-0.01,oa*1.02,ob*1.02},{h,oa*0.98,ob*0.98}},3,1/L,0,false)
	tube(cem,{{-h,ia,ib},{-h,oa*0.94,ob*0.94}},3,1/L,0,true) -- front rim: the cuff's knit edge
	tube(cem,{{-h,ia,ib},{-h+0.02,ia,ib}},3,1/L,0,true) -- inside lip, so the open front never shows the far wall's back
	self.cuff=makePart(cem,"SleeveCuff",Sleeve.CUFF,t.cuffC,parent)
	-- body: from the top of the cuff to past the elbow, centred on its middle
	local Le=math.max(len0 or 1,0.4) local Lb=Le+Sleeve.PAST_ELBOW self.L0=Lb local hb=Lb/2
	local ea,eb=oa*1.36,math.max(ob*1.5,oa*1.24) -- at the elbow, rounder than the wrist
	-- bunched folds just above the cuff: kept shallow, the firing forearm sits close to the camera
	local rings={
		{0,oa*1.03,ob*1.03},
		{0.03,oa*1.18,ob*1.18,0.05,0.4},
		{0.055,oa*1.12,ob*1.12,0.04,2.2},
		{0.08,oa*1.24,ob*1.24,0.05,4.1},
		{0.105,oa*1.16,ob*1.16,0.04,5.6},
		{0.13,oa*1.27,ob*1.27,0.05,1.3},
		{0.16,oa*1.22,ob*1.22,0.03,3.3},
		{0.21,oa*1.30,ob*1.32},
		{Le*0.55,ea*0.93,eb*0.93},
		{Le-0.05,ea,eb},
		{Le,ea,eb},
		{Lb,ea*1.05,eb*1.05},
	}
	for _,r in rings do r[1]-=hb end
	local per=math.pi*(ea+eb) -- perimeter near the elbow: one texture tile round the sleeve, square texels along it
	local bem=AS:CreateEditableMesh({})
	tube(bem,rings,1,1/per,0.66,false) -- uOff puts the fabric's seam along the palm side of the forearm
	self.body=makePart(bem,"SleeveBody",Sleeve.BODY,t.bodyC,parent)
	self.ok=self.cuff~=nil and self.body~=nil
	return self
end

-- handCF: the hand MeshPart's CFrame (HandRig part space = mesh space x k); elbow: world elbow point
function Sleeve:update(handCF,elbow)
	if not self.ok then return end
	local k=self.rig.k or 1
	local Ew=handCF:VectorToWorldSpace(self.E) local Aw=handCF:VectorToWorldSpace(self.Am)
	local F=handCF*(self.front*k)
	local Z=-Ew local X=(Aw-Z*Aw:Dot(Z)).Unit local Y=Z:Cross(X)
	local cf=CFrame.fromMatrix(F,X,Y,Z)
	self.cuff.CFrame=cf*CFrame.new(0,0,Sleeve.CUFF_LEN/2)
	local Pb=cf*Vector3.new(0,0,Sleeve.CUFF_LEN-0.03)
	local d=elbow-Pb local L=d.Magnitude+Sleeve.PAST_ELBOW
	if L<0.2 then L=0.2 end
	local Z2=d.Magnitude>1e-4 and d.Unit or Z
	local X2=(Aw-Z2*Aw:Dot(Z2)) X2=X2.Magnitude>1e-4 and X2.Unit or X local Y2=Z2:Cross(X2)
	local ms=self.body.MeshSize
	self.body.Size=Vector3.new(ms.X,ms.Y,ms.Z*L/self.L0)
	self.body.CFrame=CFrame.fromMatrix(Pb+Z2*(L/2),X2,Y2,Z2)
end

function Sleeve:setHidden(ltm)
	if self.cuff then self.cuff.LocalTransparencyModifier=ltm end
	if self.body then self.body.LocalTransparencyModifier=ltm end
end

function Sleeve:Destroy()
	if self.cuff then self.cuff:Destroy() end
	if self.body then self.body:Destroy() end
end

return Sleeve
