-- Mirror of the live Studio LocalScript StarterPlayer.StarterPlayerScripts.GripStipple (High Poly pvp place).
-- Studio is the source of truth; see docs/notes/ExtractionPvP.md, Pass 21.
-- GripStipple: stippled grip texture (a field of small raised dots, like a moulded polymer foregrip) on the canted
-- side grip (parts named SideAFG_*). Generated at runtime with EditableImage, so nothing is uploaded.
-- Reference: BCM Gunfighter short vertical grip, FDE (real product photo): stippled panel, tan ~RGB(170,145,120).
local AS=game:GetService("AssetService")
local N=64 -- texture size in pixels
local DOTS=8 -- dots across one tile
local TILE=0.035 -- studs per tile, so a dot every ~0.0044 studs
local base=Color3.fromRGB(170,145,120)

local function build()
	local okC,col=pcall(function() return AS:CreateEditableImage({Size=Vector2.new(N,N)}) end)
	local okN,nrm=pcall(function() return AS:CreateEditableImage({Size=Vector2.new(N,N)}) end)
	if not okC then warn("GripStipple: EditableImage unavailable ("..tostring(col)..")") return nil end
	local cb,nb=buffer.create(N*N*4),buffer.create(N*N*4)
	local cell=N/DOTS local rad=cell*0.34
	for y=0,N-1 do for x=0,N-1 do
		-- staggered rows of dots, wrapping at the tile edge so the tiles join without a seam
		local row=math.floor(y/cell) local ox=(row%2==1) and cell/2 or 0
		local cx=(math.floor(((x-ox)%N)/cell)+0.5)*cell+ox local cy=(row+0.5)*cell
		local dx=((x-cx+N/2)%N)-N/2 local dy=y-cy local d=math.sqrt(dx*dx+dy*dy)
		local h=math.clamp(1-d/rad,0,1) -- dot height 0..1 (a cone: faceted, not round)
		-- colour: dot tops catch a little light, the gaps between them sit darker
		local sh=0.80+0.28*h
		local i=(y*N+x)*4
		buffer.writeu8(cb,i,math.clamp(base.R*255*sh,0,255)) buffer.writeu8(cb,i+1,math.clamp(base.G*255*sh,0,255))
		buffer.writeu8(cb,i+2,math.clamp(base.B*255*sh,0,255)) buffer.writeu8(cb,i+3,255)
		-- normal map: the cone's side slopes away from the dot centre
		local nx,ny=0,0 if h>0 and d>0.01 then nx=dx/d*0.7 ny=dy/d*0.7 end
		local nz=math.sqrt(math.max(1-nx*nx-ny*ny,0))
		buffer.writeu8(nb,i,(nx*0.5+0.5)*255) buffer.writeu8(nb,i+1,(-ny*0.5+0.5)*255) buffer.writeu8(nb,i+2,(nz*0.5+0.5)*255) buffer.writeu8(nb,i+3,255)
	end end
	col:WritePixelsBuffer(Vector2.zero,Vector2.new(N,N),cb)
	if okN then nrm:WritePixelsBuffer(Vector2.zero,Vector2.new(N,N),nb) end
	return Content.fromObject(col),okN and Content.fromObject(nrm) or nil
end
local colC,nrmC=build()
if not colC then return end

local function apply(p)
	if not (p:IsA("BasePart") and p.Name:sub(1,7)=="SideAFG") then return end
	if p.Name=="SideAFG_Clamp" or p.Name=="SideAFG_ClampLip" then return end -- the rail clamp stays smooth
	if p:FindFirstChild("Stipple_Front") then return end
	for _,face in Enum.NormalId:GetEnumItems() do
		local t=Instance.new("Texture") t.Name="Stipple_"..face.Name t.Face=face
		t.StudsPerTileU=TILE t.StudsPerTileV=TILE
		t.TextureContent=colC
		if nrmC then pcall(function() t.NormalMapContent=nrmC end) end
		t.Parent=p
	end
end
for _,d in workspace:GetDescendants() do apply(d) end
workspace.DescendantAdded:Connect(apply)
local plr=game:GetService("Players").LocalPlayer
local function watch(c) for _,d in c:GetDescendants() do apply(d) end c.DescendantAdded:Connect(apply) end
watch(plr:WaitForChild("Backpack"))
plr.ChildAdded:Connect(function(c) if c:IsA("Backpack") then watch(c) end end)
-- a texture keeps its own LocalTransparencyModifier: follow the part's, so the first-person-hidden world copy of
-- the local player's gun doesn't leave its grip texture floating in view
local lastTool,list=nil,{}
game:GetService("RunService").RenderStepped:Connect(function()
	local ch=plr.Character local tool=ch and ch:FindFirstChildOfClass("Tool")
	if tool~=lastTool then lastTool=tool list={}
		if tool then for _,d in tool:GetDescendants() do if d:IsA("Texture") and d.Name:sub(1,8)=="Stipple_" then table.insert(list,d) end end end end
	for _,d in list do local p=d.Parent if p then d.LocalTransparencyModifier=p.LocalTransparencyModifier d.Transparency=p.Transparency end end
end)
