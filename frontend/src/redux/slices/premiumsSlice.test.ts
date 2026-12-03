import reducer, {
    getPolicyPremiums,
    initialState,
    patchPremium,
} from "./premiumsSlice";
import { GET_AVAILABLE_POLICIES_SUCCESS } from "../actions/types";
import { Premium } from "../reducers/types/commonTypes";

const premium = (id: number, policy: number, paid = false) =>
    ({ id, policy, paid }) as Premium;

describe("premiumsSlice", () => {
    it("indexes premiums embedded in the public policy list", () => {
        const state = reducer(initialState, {
            type: GET_AVAILABLE_POLICIES_SUCCESS,
            payload: {
                results: [
                    { id: 1, premiums: [premium(10, 1)] },
                    { id: 2, premiums: [] },
                ],
            },
        });
        expect(state.premiums).toEqual({ 1: [premium(10, 1)], 2: [] });
    });

    it("loads a policy's premiums", () => {
        let state = reducer(initialState, getPolicyPremiums.pending("r", 1));
        expect(state.getPolicyPremiumsPending).toBe(true);
        state = reducer(
            state,
            getPolicyPremiums.fulfilled([premium(10, 1)], "r", 1)
        );
        expect(state.getPolicyPremiumsPending).toBe(false);
        expect(state.premiums[1]).toEqual([premium(10, 1)]);

        state = reducer(state, getPolicyPremiums.rejected(null, "r", 1));
        expect(state.getPolicyPremiumsPending).toBe(false);
    });

    it("tracks a premium patch and swaps in the updated premium", () => {
        const arg = { policyId: 1, premiumId: 10, payload: { paid: true } };
        let state = reducer(
            initialState,
            getPolicyPremiums.fulfilled(
                [premium(10, 1), premium(11, 1)],
                "r",
                1
            )
        );
        state = reducer(state, patchPremium.pending("r", arg));
        expect(state.pendingPremiums[10]).toBe(true);

        state = reducer(
            state,
            patchPremium.fulfilled(premium(10, 1, true), "r", arg)
        );
        expect(state.pendingPremiums[10]).toBe(false);
        expect(state.premiums[1]).toEqual([
            premium(10, 1, true),
            premium(11, 1),
        ]);
    });

    it("does not crash when the patched premium's policy isn't loaded", () => {
        const arg = { policyId: 1, premiumId: 10, payload: { paid: true } };
        const state = reducer(
            initialState,
            patchPremium.fulfilled(premium(10, 1, true), "r", arg)
        );
        expect(state.pendingPremiums[10]).toBe(false);
        expect(state.premiums[1]).toBeUndefined();
    });

    it("clears the pending flag when a patch fails", () => {
        const arg = { policyId: 1, premiumId: 10, payload: { paid: true } };
        let state = reducer(initialState, patchPremium.pending("r", arg));
        state = reducer(state, patchPremium.rejected(null, "r", arg));
        expect(state.pendingPremiums[10]).toBe(false);
    });
});
