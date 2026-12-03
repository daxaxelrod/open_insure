import { rootReducer } from "./store";
import { LOGOUT } from "./actions/types";
import { setClaimsForPolicy } from "./slices/claimsSlice";
import { Claim } from "./reducers/types/commonTypes";

describe("rootReducer", () => {
    it("clears non-auth state on logout", () => {
        let state = rootReducer(undefined, { type: "@@INIT" });
        const pristine = state;
        state = rootReducer(
            state,
            setClaimsForPolicy({ policyId: 5, claims: [{ id: 1 } as Claim] })
        );
        expect(state.claims.claims[5]).toHaveLength(1);

        state = rootReducer(state, { type: LOGOUT });

        expect(state.claims).toEqual(pristine.claims);
        expect(state.policies).toEqual(pristine.policies);
        expect(state.auth.currentUser).toEqual({});
    });
});
