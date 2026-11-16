namespace CopsAndRobbers.AimAssist
{
    public enum TargetBone
    {
        Head,
        Chest,
        Auto
    }

    public enum TargetPriority
    {
        ClosestToCrosshair,
        ClosestDistance,
        LowestHealth
    }

    public enum TeamFilter
    {
        All,
        CopsOnly,
        RobbersOnly
    }

    public enum Team
    {
        Cop,
        Robber
    }
}
