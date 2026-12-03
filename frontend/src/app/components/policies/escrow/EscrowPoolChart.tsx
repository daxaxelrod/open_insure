import React, { useEffect } from "react";
import {
    Chart as ChartJS,
    CategoryScale,
    LinearScale,
    PointElement,
    LineElement,
    Title,
    Tooltip,
    Legend,
} from "chart.js";
import { Line } from "react-chartjs-2";
import { getPolicyPremiums } from "../../../../redux/slices/premiumsSlice";
import { useAppDispatch, useAppSelector } from "../../../../redux/hooks";
import { useParams } from "react-router-dom";
import dayjs from "../../../utils/dayjs";
import { Policy, Premium } from "../../../../redux/reducers/types/commonTypes";

ChartJS.register(
    CategoryScale,
    LinearScale,
    PointElement,
    LineElement,
    Title,
    Tooltip,
    Legend
);

const projectedBalanceColor = "#69c0ff";

export default function EscrowPoolChart() {
    const { id } = useParams();
    const policyId = parseInt(id || "");
    const dispatch = useAppDispatch();
    const premiums = useAppSelector(
        (state) => state.premiums.premiums?.[policyId]
    );
    const getPolicyPremiumsPending = useAppSelector(
        (state) => state.premiums.getPolicyPremiumsPending
    );

    const policy: Policy = useAppSelector((state) =>
        state.policies.publicPolicies.find((p: Policy) => p?.id === policyId)
    );

    const paidPolicyClaims =
        policy?.claims?.filter((c) => c.paid_on !== null) ?? [];

    // todo! Account for paid claims draw

    useEffect(() => {
        if (!premiums && !getPolicyPremiumsPending && policyId) {
            dispatch(getPolicyPremiums(policyId));
        }
    }, [premiums, getPolicyPremiumsPending, policyId]);

    // copy before sorting: sort() mutates in place and `premiums` is store state
    const sortedPremiums =
        [...(premiums ?? [])].sort((a: Premium, b: Premium) => {
            return dayjs(a.due_date).unix() - dayjs(b.due_date).unix();
        });

    const premiumsBinnedByDueDate: Record<string, Premium[]> =
        sortedPremiums.reduce((acc: any, premium: Premium) => {
            const dueDate = dayjs(premium.due_date).format("MMM DD, YYYY");
            const dateKeys = Object.keys(acc);
            if (dateKeys.includes(dueDate)) {
                acc[dueDate].push(premium);
            } else {
                acc[dueDate] = [premium];
            }
            return acc;
        }, {});

    const paidPremiumsPerMonth = Object.keys(premiumsBinnedByDueDate)
        // .filter((date: string) => {
        //     // filter out premiums later than now
        //     let premiumDueDateInQuestion = dayjs(date, "MMM DD, YYYY")
        //     return premiumDueDateInQuestion.isSameOrBefore(now);
        // })
        .map((date: string) => {
            const paidClaimsInMonth = paidPolicyClaims.filter((c) => {
                return (
                    c.paid_on &&
                    dayjs(c.paid_on).isSame(
                        dayjs(date, "MMM DD, YYYY"),
                        "month"
                    )
                );
            });
            const netPaidClaimsInMonth = paidClaimsInMonth.reduce(
                (acc, claim) => {
                    return acc + claim.amount / 100;
                },
                0
            );

            const premiumsOnDueDate = premiumsBinnedByDueDate[date];
            const netPremiumsPaidInMonth = premiumsOnDueDate
                .filter((premium: Premium) => {
                    return premium.paid;
                })
                .reduce((acc: number, premium: Premium) => {
                    return acc + premium.amount / 100;
                }, 0);
            return netPremiumsPaidInMonth - netPaidClaimsInMonth;
        });

    const cummulativePaidPremiums = paidPremiumsPerMonth.reduce(
        (acc: number[], totalPaidInForMonth: number, index) => {
            const intermediateSum = paidPremiumsPerMonth
                .slice(0, index)
                .reduce((existingAcc: number, val: number) => {
                    return existingAcc + val;
                }, 0);

            acc.push(intermediateSum + totalPaidInForMonth);
            return acc;
        },
        []
    );

    // paidPolicyClaims;

    const data = {
        labels: Object.keys(premiumsBinnedByDueDate).map((dateStr) => {
            return dayjs(dateStr, "MMM DD, YYYY").format("MMM 'YY");
        }),
        datasets: [
            {
                id: 1,
                label: "Escrow Balance",
                data: cummulativePaidPremiums,
                backgroundColor: projectedBalanceColor,
                borderColor: projectedBalanceColor,
            },
        ],
    };

    return <Line datasetIdKey="id" data={data} />;
}
