import { createAsyncThunk, createSlice, PayloadAction } from "@reduxjs/toolkit";
import * as API from "../../networking/claims";
import { Claim, ClaimComment } from "../reducers/types/commonTypes";

/** Shape of the API's 400 body when a claim can't be created. */
export interface ClaimCreationError {
    premiums?: { message?: string; missed_premiums?: string[] };
    [field: string]: unknown;
}

export interface ClaimsState {
    // policyId -> Claim[]
    claims: Record<number, Claim[]>;
    claimCreationPending: boolean;
    getClaimsPending: boolean;
    creationError: { policyId: number; payload?: ClaimCreationError } | null;
    // claimId -> ClaimComment[]
    comments: Record<number, ClaimComment[]>;
    // we only expect to get one comment set at a time
    // no need for more complex pending states
    commentsPending: boolean;
    createCommentPending: boolean;
}

export const initialState: ClaimsState = {
    claims: {},
    claimCreationPending: false,
    getClaimsPending: false,
    creationError: null,
    comments: {},
    commentsPending: false,
    createCommentPending: false,
};

/** Body of a failed axios request, if there was one. */
const responseData = <T>(error: unknown) =>
    (error as { response?: { data?: T } })?.response?.data;

export const createClaim = createAsyncThunk<
    Claim,
    { policyId: number; values: API.ClaimCreationPayload },
    { rejectValue: ClaimCreationError | undefined }
>("claims/createClaim", async ({ policyId, values }, { rejectWithValue }) => {
    try {
        const response = await API.createClaim(policyId, values);
        return response.data;
    } catch (error) {
        return rejectWithValue(responseData<ClaimCreationError>(error));
    }
});

export const getClaimsForPolicy = createAsyncThunk(
    "claims/getClaimsForPolicy",
    async (policyId: number) => {
        const response = await API.getClaimsForPolicy(policyId);
        return response.data;
    }
);

// sometimes I ask myself why I nest the urls like this
// I like to say that it makes it easier to understand the model relationships, even if it has no technical need
export const getClaimComments = createAsyncThunk(
    "claims/getClaimComments",
    async ({ policyId, claimId }: { policyId: number; claimId: number }) => {
        const response = await API.getClaimComments(policyId, claimId);
        return response.data;
    }
);

export const createClaimComment = createAsyncThunk(
    "claims/createClaimComment",
    async ({
        policyId,
        claimId,
        values,
    }: {
        policyId: number;
        claimId: number;
        values: API.ClaimCommentCreationPayload;
    }) => {
        const response = await API.createClaimComment(
            policyId,
            claimId,
            values
        );
        return response.data;
    }
);

export const deleteClaimComment = createAsyncThunk(
    "claims/deleteClaimComment",
    async ({
        policyId,
        claimId,
        commentId,
    }: {
        policyId: number;
        claimId: number;
        commentId: number;
    }) => {
        await API.deleteClaimComment(policyId, claimId, commentId);
    }
);

export const patchCurrentUserClaimVote = createAsyncThunk(
    "claims/patchCurrentUserClaimVote",
    async ({
        claimId,
        claimApprovalId,
        decision,
    }: {
        policyId: number;
        claimId: number;
        claimApprovalId: number;
        // maybe this could be more nuanced in the future
        // aka a user could vote for a partial payout
        decision: boolean;
    }) => {
        const response = await API.patchCurrentUserClaimVote(
            claimId,
            claimApprovalId,
            decision
        );
        return response.data;
    }
);

// only the escrow agent can hit this, backend enforced
export const markClaimPaid = createAsyncThunk(
    "claims/markClaimPaid",
    async ({ policyId, claimId }: { policyId: number; claimId: number }) => {
        await API.markClaimPaid(policyId, claimId);
    }
);

const claimsSlice = createSlice({
    name: "claims",
    initialState,
    reducers: {
        setClaimsForPolicy(
            state,
            action: PayloadAction<{ policyId: number; claims: Claim[] }>
        ) {
            state.claims[action.payload.policyId] = action.payload.claims;
        },
    },
    extraReducers: (builder) => {
        builder
            .addCase(createClaim.pending, (state) => {
                state.claimCreationPending = true;
            })
            .addCase(createClaim.fulfilled, (state, action) => {
                const { policyId } = action.meta.arg;
                (state.claims[policyId] ??= []).push(action.payload);
                state.claimCreationPending = false;
            })
            .addCase(createClaim.rejected, (state, action) => {
                state.claimCreationPending = false;
                state.creationError = {
                    policyId: action.meta.arg.policyId,
                    payload: action.payload,
                };
            })

            .addCase(getClaimsForPolicy.pending, (state) => {
                state.getClaimsPending = true;
            })
            .addCase(getClaimsForPolicy.fulfilled, (state, action) => {
                state.getClaimsPending = false;
                // assume this is called rather early and we don't have to merge with existing claims
                state.claims[action.meta.arg] = action.payload;
            })
            .addCase(getClaimsForPolicy.rejected, (state) => {
                state.getClaimsPending = false;
            })

            .addCase(getClaimComments.pending, (state) => {
                state.commentsPending = true;
            })
            .addCase(getClaimComments.fulfilled, (state, action) => {
                state.commentsPending = false;
                // an empty response leaves previously loaded comments alone
                if (action.payload?.length) {
                    state.comments[action.meta.arg.claimId] = action.payload;
                }
            })
            .addCase(getClaimComments.rejected, (state) => {
                state.commentsPending = false;
            })

            .addCase(createClaimComment.pending, (state) => {
                state.createCommentPending = true;
            })
            .addCase(createClaimComment.fulfilled, (state, action) => {
                state.createCommentPending = false;
                (state.comments[action.meta.arg.claimId] ??= []).push(
                    action.payload
                );
            })
            .addCase(createClaimComment.rejected, (state) => {
                state.createCommentPending = false;
            })

            .addCase(deleteClaimComment.fulfilled, (state, action) => {
                // DELETE_CLAIM_COMMENT_SUCCESS used to be dispatched but never
                // handled, so a deleted comment stayed on screen
                const { claimId, commentId } = action.meta.arg;
                const comments = state.comments[claimId];
                if (comments) {
                    state.comments[claimId] = comments.filter(
                        (c) => c.id !== commentId
                    );
                }
            })

            .addCase(patchCurrentUserClaimVote.fulfilled, (state, action) => {
                const { policyId, claimId } = action.meta.arg;
                const claim = state.claims[policyId]?.find(
                    (c) => c.id === claimId
                );
                const idx =
                    claim?.approvals?.findIndex(
                        (a) => a.id === action.payload.id
                    ) ?? -1;
                if (claim && idx !== -1) {
                    claim.approvals[idx] = action.payload;
                }
            });
    },
});

export const { setClaimsForPolicy } = claimsSlice.actions;
export default claimsSlice.reducer;
