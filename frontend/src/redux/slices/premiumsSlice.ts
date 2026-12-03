import { createAsyncThunk, createSlice, PayloadAction } from "@reduxjs/toolkit";
import * as API from "../../networking/premiums";
import { GET_AVAILABLE_POLICIES_SUCCESS } from "../actions/types";
import { Policy, Premium } from "../reducers/types/commonTypes";

export interface PremiumsState {
    // policyId -> Premium[]
    premiums: Record<number, Premium[]>;
    getPolicyPremiumsPending: boolean;
    pendingPremiums: Record<number, boolean>; // premiumId -> isPending
}

export const initialState: PremiumsState = {
    premiums: {},
    getPolicyPremiumsPending: false,
    pendingPremiums: {},
};

export const getPolicyPremiums = createAsyncThunk(
    "premiums/getPolicyPremiums",
    async (policyId: number) => {
        const response = await API.getPolicyPremiums(policyId);
        return response.data;
    }
);

export const patchPremium = createAsyncThunk(
    "premiums/patchPremium",
    async ({
        policyId,
        premiumId,
        payload,
    }: {
        policyId: number;
        premiumId: number;
        payload: API.PremiumPatchPayload;
    }) => {
        const response = await API.patchPremium(policyId, premiumId, payload);
        return response.data;
    }
);

const premiumsSlice = createSlice({
    name: "premiums",
    initialState,
    reducers: {},
    extraReducers: (builder) => {
        builder
            // the public policy list embeds each policy's premiums
            .addCase(
                GET_AVAILABLE_POLICIES_SUCCESS,
                (
                    state,
                    action: PayloadAction<
                        { results: Policy[] },
                        typeof GET_AVAILABLE_POLICIES_SUCCESS
                    >
                ) => {
                    for (const policy of action.payload.results) {
                        state.premiums[policy.id] = policy.premiums;
                    }
                }
            )
            .addCase(getPolicyPremiums.pending, (state) => {
                state.getPolicyPremiumsPending = true;
            })
            .addCase(getPolicyPremiums.fulfilled, (state, action) => {
                state.premiums[action.meta.arg] = action.payload;
                state.getPolicyPremiumsPending = false;
            })
            .addCase(getPolicyPremiums.rejected, (state) => {
                state.getPolicyPremiumsPending = false;
            })
            .addCase(patchPremium.pending, (state, action) => {
                state.pendingPremiums[action.meta.arg.premiumId] = true;
            })
            .addCase(patchPremium.fulfilled, (state, action) => {
                const updated = action.payload;
                state.pendingPremiums[updated.id] = false;
                const list = state.premiums[updated.policy];
                if (list) {
                    // previously crashed if this policy's premiums weren't loaded
                    const idx = list.findIndex((p) => p.id === updated.id);
                    if (idx !== -1) list[idx] = updated;
                }
            })
            .addCase(patchPremium.rejected, (state, action) => {
                state.pendingPremiums[action.meta.arg.premiumId] = false;
            });
    },
});

export default premiumsSlice.reducer;
