import { Premium } from "../redux/reducers/types/commonTypes";
import { axiosInstance } from "./api";

export type PremiumPatchPayload = Partial<Premium>;

export const patchPremium = (
    policyId: number,
    premiumId: number,
    payload: PremiumPatchPayload
) => {
    return axiosInstance.patch<Premium>(
        `/api/v1/policies/${policyId}/premiums/${premiumId}/`,
        payload
    );
};

export const getPolicyPremiums = (policyId: number) => {
    return axiosInstance.get<Premium[]>(
        `/api/v1/policies/${policyId}/premiums/`
    );
};

export const public_getHypotheticalQuote = (payload: any) => {
    return axiosInstance.post(`/api/v1/public/quote/`, payload);
};
