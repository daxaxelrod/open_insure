import React from "react";
import { Tag } from "antd";
import { Claim } from "../../../../../redux/reducers/types/commonTypes";

export default function ClaimStatusBar({
    claim,
    policyMajorityThreshold,
}: {
    claim: Claim;
    policyMajorityThreshold: number;
}) {
    const hasEvidence = claim?.evidence?.length > 0;
    const approvalsNeeded = Math.ceil(
        claim.approvals.length * (policyMajorityThreshold / 100)
    );
    const denialsNeededToReject = claim.approvals.length - approvalsNeeded || 1;
    const deniedVotes = claim.approvals.filter(
        (a) => a.approved === false
    ).length;

    const isClaimDenied = deniedVotes >= denialsNeededToReject;

    if (!hasEvidence) {
        return <div>Setup Mode</div>;
    } else {
        return (
            <div
                style={{
                    display: "flex",
                    justifyContent: "space-between",
                }}
            >
                <span>${claim.amount / 100}</span>
                <span>
                    {claim?.paid_on ? (
                        <Tag color="green">Paid</Tag>
                    ) : claim.is_approved ? (
                        <Tag color="purple">Approved</Tag>
                    ) : isClaimDenied ? (
                        <Tag color="red">Rejected</Tag>
                    ) : (
                        <Tag color="blue">Actively Voting</Tag>
                    )}
                </span>
            </div>
        );
    }
}
