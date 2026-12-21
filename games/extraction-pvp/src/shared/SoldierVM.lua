--!strict
-- SoldierVM (pass 29)
-- Drives the imported soldier arms + AS Val viewmodel (one skinned MeshPart "VM_Arms" with 49 bones,
-- plus rigid gun MeshParts) between the hipfire pose (= the mesh's rest pose) and the ADS pose.
--
-- Pose data lives in ReplicatedStorage.VMSoldierPose (generated from the two .blend files).
-- All pose data is in "camera space": +X right, +Y up, -Z forward, origin at the eye, in studs.
--
-- The importer may rotate/scale the FBX, so on setup we fit a similarity transform
-- (camera space -> the arms part's local space) from the bones' rest positions instead of guessing axes.
--
-- Bone maths: target world of bone i = D_i(t) * Rest_i (part-local), where D_i(t) = identity:Lerp(delta_i, t).
-- With world_i = world_parent * bone.CFrame * bone.Transform this gives
--   Transform_i = Rest_i^-1 * D_parent(t)^-1 * D_i(t) * Rest_i

local SoldierVM = {}
SoldierVM.__index = SoldierVM

type PoseList = { number }

local function toCF(l: PoseList, k: number): CFrame
	return CFrame.new(l[10] * k, l[11] * k, l[12] * k, l[1], l[2], l[3], l[4], l[5], l[6], l[7], l[8], l[9])
end

local function basis(a: Vector3, b: Vector3, c: Vector3): CFrame
	local e1 = (b - a).Unit
	local v = c - a
	local e2 = (v - e1 * v:Dot(e1)).Unit
	local e3 = e1:Cross(e2)
	return CFrame.fromMatrix(Vector3.zero, e1, e2, e3)
end

-- model: the imported Model (contains MeshPart VM_Arms with Bones, and VM_Gun_* / VM_Holo_* / VM_Laser parts)
function SoldierVM.new(model: Model, pose: any)
	local self = setmetatable({}, SoldierVM)
	self.model = model
	self.pose = pose
	local arms = model:FindFirstChild("VM_Arms", true) :: MeshPart
	assert(arms and arms:IsA("MeshPart"), "SoldierVM: VM_Arms MeshPart not found")
	self.arms = arms

	-- bones by name, all Transforms reset so we read the rest pose
	local bones: { [string]: Bone } = {}
	for _, d in model:GetDescendants() do
		if d:IsA("Bone") then
			d.Transform = CFrame.identity
			bones[d.Name] = d
		end
	end
	self.bones = bones

	-- fit camera space -> part-local space from three spread-out bones
	local function restLocal(name: string): Vector3
		local b = bones[name]
		assert(b, "SoldierVM: bone missing " .. name)
		return arms.CFrame:PointToObjectSpace(b.WorldPosition)
	end
	local function restCam(name: string): Vector3
		local l = pose.bones[name].rest
		return Vector3.new(l[10], l[11], l[12])
	end
	local A, B, Cn = "CC_Base_R_Hand_081", "CC_Base_L_Hand_055", "CC_Base_L_Upperarm_050"
	local la, lb, lc = restLocal(A), restLocal(B), restLocal(Cn)
	local ca, cb, cc = restCam(A), restCam(B), restCam(Cn)
	local k = (lb - la).Magnitude / (cb - ca).Magnitude
	local rot = basis(la, lb, lc) * basis(ca, cb, cc):Inverse()
	local X = CFrame.new(la - rot:VectorToWorldSpace(ca * k)) * rot
	self.k = k
	self.X = X -- maps k-scaled camera space -> arms part-local
	self.Xi = X:Inverse()

	-- residual over every bone, so a bad fit shows up in the log
	local worst = 0
	for name, b in pose.bones do
		if bones[name] then
			local l = b.rest
			local p = X * (Vector3.new(l[10], l[11], l[12]) * k)
			worst = math.max(worst, (p - restLocal(name)).Magnitude)
		end
	end
	self.fitError = worst

	-- per-bone rest frames (part-local) and deltas mapped into part-local space
	self.order = {}
	self.restL = {}
	self.deltaL = {}
	self.parentOf = {}
	for name, b in pose.bones do
		local bone = bones[name]
		if bone then
			self.restL[name] = arms.CFrame:ToObjectSpace(bone.WorldCFrame)
			self.deltaL[name] = X * toCF(b.delta, k) * self.Xi
			local p = bone.Parent
			self.parentOf[name] = (p and p:IsA("Bone") and pose.bones[p.Name]) and p.Name or nil
			table.insert(self.order, name)
		end
	end
	self.gunDeltaL = X * toCF(pose.gunDelta, k) * self.Xi

	-- rigid parts: rest offset relative to the arms part
	self.rigid = {}
	for _, d in model:GetDescendants() do
		if d:IsA("BasePart") then
			d.Anchored = true
			d.CanCollide = false
			d.CanQuery = false
			d.CanTouch = false
			d.CastShadow = false
			if d ~= arms then
				self.rigid[d] = arms.CFrame:ToObjectSpace(d.CFrame)
			end
		end
	end
	return self
end

-- camCF: where the eye is (normally Camera.CFrame, plus any sway/recoil offset)
-- t: 0 = hipfire, 1 = ADS
function SoldierVM:update(camCF: CFrame, t: number)
	t = math.clamp(t, 0, 1)
	local armsCF = camCF * self.Xi
	self.arms.CFrame = armsCF
	local D: { [string]: CFrame } = {}
	for _, name in self.order do
		D[name] = CFrame.identity:Lerp(self.deltaL[name], t)
	end
	for _, name in self.order do
		local R = self.restL[name]
		local pn = self.parentOf[name]
		local Dp = pn and D[pn] or CFrame.identity
		self.bones[name].Transform = R:Inverse() * Dp:Inverse() * D[name] * R
	end
	local G = CFrame.identity:Lerp(self.gunDeltaL, t)
	for part, off in self.rigid do
		part.CFrame = armsCF * G * off
	end
end

function SoldierVM:setVisible(on: boolean)
	for _, d in self.model:GetDescendants() do
		if d:IsA("BasePart") then
			d.LocalTransparencyModifier = on and 0 or 1
		end
	end
end

return SoldierVM
