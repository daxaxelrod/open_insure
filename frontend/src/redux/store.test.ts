import { rootReducer } from "./store";
import { GET_CLAIMS_FOR_POLICY_SUCCESS, LOGOUT } from "./actions/types";

describe("rootReducer", () => {
    it("clears non-auth state on logout", () => {
        let state = rootReducer(undefined, { type: "@@INIT" });
        const pristine = state;
        state = rootReducer(state, {
            type: GET_CLAIMS_FOR_POLICY_SUCCESS,
            payload: [{ id: 1 }],
            policyId: 5,
        });
        expect(state.claims.claims[5]).toHaveLength(1);

        state = rootReducer(state, { type: LOGOUT });

        expect(state.claims).toEqual(pristine.claims);
        expect(state.policies).toEqual(pristine.policies);
        expect(state.auth.currentUser).toEqual({});
    });
});
