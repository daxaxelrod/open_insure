export const getCostPerType = (
    _repairType: string,
    _assetType: string | undefined
) => {
    return Math.round(100 + Math.random() * 100);
};
