import reducer, {
    createClaim,
    createClaimComment,
    deleteClaimComment,
    getClaimComments,
    getClaimsForPolicy,
    initialState,
    patchCurrentUserClaimVote,
    setClaimsForPolicy,
} from "./claimsSlice";
import {
    Claim,
    ClaimApproval,
    ClaimComment,
} from "../reducers/types/commonTypes";

const claim = (id: number, extra: Partial<Claim> = {}) =>
    ({ id, approvals: [], ...extra }) as unknown as Claim;
const comment = (id: number) => ({ id, comment: `c${id}` }) as ClaimComment;
const values = { title: "t", description: "d", amount: 1 };

describe("claimsSlice", () => {
    it("tracks claim creation and appends to a policy with no loaded claims", () => {
        const arg = { policyId: 3, values };
        let state = reducer(initialState, createClaim.pending("r", arg));
        expect(state.claimCreationPending).toBe(true);

        state = reducer(state, createClaim.fulfilled(claim(7), "r", arg));
        expect(state.claims[3]).toEqual([claim(7)]);
        expect(state.claimCreationPending).toBe(false);
    });

    it("records the API error body when creation is rejected", () => {
        const arg = { policyId: 3, values };
        const body = { premiums: { message: "behind on premiums" } };
        const state = reducer(
            initialState,
            createClaim.rejected(null, "r", arg, body)
        );
        expect(state.claimCreationPending).toBe(false);
        expect(state.creationError).toEqual({ policyId: 3, payload: body });
    });

    it("replaces a policy's claims on fetch / set", () => {
        let state = reducer(initialState, getClaimsForPolicy.pending("r", 2));
        expect(state.getClaimsPending).toBe(true);
        state = reducer(
            state,
            getClaimsForPolicy.fulfilled([claim(1)], "r", 2)
        );
        expect(state.getClaimsPending).toBe(false);
        expect(state.claims[2]).toEqual([claim(1)]);

        state = reducer(
            state,
            setClaimsForPolicy({ policyId: 2, claims: [claim(5)] })
        );
        expect(state.claims[2]).toEqual([claim(5)]);
    });

    it("stores fetched comments but keeps existing ones on an empty response", () => {
        const arg = { policyId: 1, claimId: 9 };
        let state = reducer(initialState, getClaimComments.pending("r", arg));
        expect(state.commentsPending).toBe(true);
        state = reducer(
            state,
            getClaimComments.fulfilled([comment(1)], "r", arg)
        );
        expect(state.comments[9]).toEqual([comment(1)]);

        state = reducer(state, getClaimComments.fulfilled([], "r", arg));
        expect(state.commentsPending).toBe(false);
        expect(state.comments[9]).toEqual([comment(1)]);
    });

    it("appends created comments and removes deleted ones", () => {
        const arg = {
            policyId: 1,
            claimId: 9,
            values: { comment: "x", claim: 9 },
        };
        let state = reducer(initialState, createClaimComment.pending("r", arg));
        expect(state.createCommentPending).toBe(true);
        state = reducer(
            state,
            createClaimComment.fulfilled(comment(1), "r", arg)
        );
        state = reducer(
            state,
            createClaimComment.fulfilled(comment(2), "r", arg)
        );
        expect(state.createCommentPending).toBe(false);
        expect(state.comments[9]).toEqual([comment(1), comment(2)]);

        state = reducer(
            state,
            deleteClaimComment.fulfilled(undefined, "r", {
                policyId: 1,
                claimId: 9,
                commentId: 1,
            })
        );
        expect(state.comments[9]).toEqual([comment(2)]);
    });

    it("replaces the matching approval after a vote", () => {
        const before = { id: 4, approved: false } as ClaimApproval;
        const after = { id: 4, approved: true } as ClaimApproval;
        const other = { id: 5, approved: false } as ClaimApproval;
        const start = reducer(
            initialState,
            setClaimsForPolicy({
                policyId: 1,
                claims: [claim(9, { approvals: [before, other] })],
            })
        );
        const state = reducer(
            start,
            patchCurrentUserClaimVote.fulfilled(after, "r", {
                policyId: 1,
                claimId: 9,
                claimApprovalId: 4,
                decision: true,
            })
        );
        expect(state.claims[1][0].approvals).toEqual([after, other]);
        // previous state untouched (Immer)
        expect(start.claims[1][0].approvals).toEqual([before, other]);
    });
});
