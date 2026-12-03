import claimsReducer from "./claimsReducer";
import {
    CREATE_CLAIM_COMMENT_SUCCESS,
    CREATE_CLAIM_SUCCESS,
} from "../actions/types";

describe("claimsReducer", () => {
    const initial = claimsReducer(undefined, { type: "@@INIT" });

    it("adds a created claim when no claims were loaded for the policy", () => {
        // used to throw "TypeError: {} is not iterable"
        const claim = { id: 7 };
        const state = claimsReducer(initial, {
            type: CREATE_CLAIM_SUCCESS,
            payload: claim,
            policyId: 3,
        });
        expect(state.claims[3]).toEqual([claim]);
        expect(state.claimCreationPending).toBe(false);
    });

    it("adds a created comment when no comments were loaded for the claim", () => {
        const comment = { id: 1, comment: "hi" };
        const state = claimsReducer(initial, {
            type: CREATE_CLAIM_COMMENT_SUCCESS,
            payload: comment,
            claimId: 9,
        });
        expect(state.comments[9]).toEqual([comment]);
    });
});
