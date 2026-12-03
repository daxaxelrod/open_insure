import React, { useEffect, useState } from "react";
import {
    Checkbox,
    Col,
    notification,
    Popconfirm,
    Table,
    Row,
    Spin,
    Tooltip,
    Typography,
} from "antd";
import { useParams } from "react-router-dom";
import { useAppDispatch, useAppSelector } from "../../../../redux/hooks";
import {
    PodMembership,
    Policy,
    Premium,
    Risk,
    User,
} from "../../../../redux/reducers/types/commonTypes";
import dayjs from "../../../utils/dayjs";
import { getHumanReadablePaymentFrequencyForPolicy } from "../utils/riskUtils";
import colors from "../../../constants/colors";
import {
    getPolicyPremiums,
    patchPremium,
} from "../../../../redux/slices/premiumsSlice";
import type { ColumnsType } from "antd/es/table";

import "../../../styles/dashboard/PolicyPremiumDetails.css";
import { CheckboxChangeEvent } from "antd/es/checkbox";
import { formatCents } from "../../../utils/moneyUtils";

const { Title, Paragraph } = Typography;

interface PremiumRowType {
    key: React.Key;
    monthNumber: number;
    dueDate: string;
}

export default function PolicyPremiums() {
    const { id } = useParams();
    const policyId = parseInt(id || "");
    const dispatch = useAppDispatch();
    const [api] = notification.useNotification();
    const [isUnpaidWarningOpen, setIsUnpaidWarningOpen] = useState(false);
    const [localFocusedPremiumId, setLocalFocusedPremiumId] =
        useState<number>(-1);
    const policy: Policy = useAppSelector((state) =>
        state.policies.publicPolicies.find((p: Policy) => p.id === policyId)
    );
    const currentUser = useAppSelector((state) => state.auth.currentUser);
    const getPolicyPremiumsPending = useAppSelector(
        (state) => state.premiums.getPolicyPremiumsPending
    );
    const risks = useAppSelector((state) => state.risk.policyRisks?.[policyId]);

    const togglePremiumPaid = (paidValue: boolean, premiumId: number) => {
        if (isMember) {
            if (!paidValue) {
                setLocalFocusedPremiumId(premiumId);
                setIsUnpaidWarningOpen(true);
            } else {
                dispatch(
                    patchPremium({
                        policyId,
                        premiumId,
                        payload: { paid: paidValue },
                    })
                );
            }
        } else {
            api.warning({
                message: "Only policy members can modify premiums",
                placement: "top",
            });
        }
    };

    const confirmPopover = () => {
        if (localFocusedPremiumId !== -1) {
            setIsUnpaidWarningOpen(false);
            dispatch(
                patchPremium({
                    policyId,
                    premiumId: localFocusedPremiumId,
                    payload: { paid: false },
                })
            );
            setLocalFocusedPremiumId(-1);
        }
    };

    const closePopover = () => {
        setIsUnpaidWarningOpen(false);
        setLocalFocusedPremiumId(-1);
    };

    const premiums = useAppSelector(
        (state) => state.premiums.premiums?.[policyId]
    );

    const pendingPremiums = useAppSelector(
        (state) => state.premiums.pendingPremiums
    );

    const isMember =
        currentUser.id !== undefined &&
        policy?.pod &&
        policy?.pod.members?.some((m: User) => m.id === currentUser.id);

    const columns: ColumnsType<PremiumRowType> = [
        {
            title: "Month Number",
            dataIndex: "monthNumber",
            key: "month_number",
        },
        {
            title: "Due Date",
            dataIndex: "dueDate",
            render: (dueDate: string) => dayjs(dueDate).format("MMM Do, YYYY"),
            key: "dueDate",
        },
        ...(policy?.pod?.members
            ?.filter((member: User) => {
                // filter out users who dont have risks
                return (
                    risks?.find((r: Risk) => r.user === member?.id)
                        ?.premium_amount !== undefined
                );
            })
            ?.map((user: User) => {
                return {
                    title: () => {
                        const userPremium =
                            risks?.find((r: Risk) => r.user === user?.id)
                                ?.premium_amount || 0;

                        const totalPaid = premiums
                            ?.filter((premium: Premium) => {
                                return (
                                    premium.payer === user.id && premium.paid
                                );
                            })
                            ?.reduce((sum: number, premium: Premium) => {
                                return sum + premium.amount;
                            }, 0);

                        return (
                            <div>
                                <div className="ant-table-thead">
                                    {user.first_name} {user.last_name}
                                </div>
                                <div className="ant-table-thead">
                                    ${formatCents(totalPaid)} Paid total
                                </div>
                                <div className="ant-table-thead">
                                    ${formatCents(userPremium)}&nbsp;
                                    {getHumanReadablePaymentFrequencyForPolicy(
                                        policy
                                    )}
                                </div>
                            </div>
                        );
                    },

                    render: (text: string, record: any) => {
                        const userSpecificInfo = record[user.id];
                        const isPremiumPastDue = dayjs().isAfter(
                            dayjs(record.dueDate)
                        );

                        const accountingUser = policy?.pod?.members?.find(
                            (user: User) =>
                                user.id === userSpecificInfo?.marked_paid_by
                        );
                        const userMembership = policy?.pod?.memberships?.find(
                            (membership: PodMembership) => {
                                return membership.user === user.id;
                            }
                        );

                        const isPremiumDueBeforeJoining = userMembership
                            ? dayjs(userMembership?.joined_at).isAfter(
                                  dayjs(record.dueDate)
                              )
                            : false;

                        const isPending = userSpecificInfo?.pending;

                        return userSpecificInfo ? (
                            isPending ? (
                                <Spin />
                            ) : (
                                <Popconfirm
                                    title="Are you sure you want to mark this as unpaid?"
                                    disabled={!isUnpaidWarningOpen}
                                    onConfirm={confirmPopover}
                                    onCancel={closePopover}
                                    okText="Yes"
                                    cancelText="No"
                                >
                                    {isPremiumDueBeforeJoining ? (
                                        <span
                                            style={{ color: colors.gray6 }}
                                        ></span>
                                    ) : (
                                        <Checkbox
                                            onChange={(
                                                e: CheckboxChangeEvent
                                            ) =>
                                                togglePremiumPaid(
                                                    e.target.checked,
                                                    userSpecificInfo?.premiumId
                                                )
                                            }
                                            checked={userSpecificInfo?.paid}
                                        >
                                            {userSpecificInfo?.paid ? (
                                                <Tooltip
                                                    trigger={"hover"}
                                                    title={`Marked Paid by ${
                                                        accountingUser?.first_name
                                                            ? `${accountingUser?.first_name} ${accountingUser?.last_name}`
                                                            : "an admin user, don't know who"
                                                    } on ${dayjs(
                                                        userSpecificInfo?.paid_date
                                                    ).format("MMMM Do, YYYY")}`}
                                                    color="black"
                                                >
                                                    <span className="premium-paid-link-tooltip-text">
                                                        Paid
                                                    </span>
                                                </Tooltip>
                                            ) : isPremiumPastDue ? (
                                                <span
                                                    style={{
                                                        color: colors.alert1,
                                                    }}
                                                >
                                                    Overdue
                                                </span>
                                            ) : (
                                                "Not paid"
                                            )}
                                        </Checkbox>
                                    )}
                                </Popconfirm>
                            )
                        ) : null;
                    },
                    key: user.id,
                };
            }) || []),
    ];

    const premiumsByMonth = premiums?.reduce(
        (
            accumulator: Record<string, Record<number, any>>,
            premium: Premium
        ) => {
            const data = {
                paid: premium.paid,
                amount: premium.amount,
                marked_paid_by: premium.marked_paid_by,
                paid_date: premium.paid_date,
                premiumId: premium.id,
                pending: pendingPremiums[premium.id],
            };

            if (!accumulator[premium.due_date]) {
                accumulator[premium.due_date] = {
                    [premium.payer]: data,
                };
            } else {
                accumulator[premium.due_date][premium.payer] = data;
            }

            return accumulator;
        },
        {}
    );

    const tableData: PremiumRowType[] = [];
    if (premiumsByMonth) {
        const monthKeys = Object.keys(premiumsByMonth).sort(
            (a, b) => dayjs(a).unix() - dayjs(b).unix()
        );
        for (let index = 0; index < monthKeys.length; index++) {
            let rowData: PremiumRowType;
            const month = monthKeys[index];
            const premiumsByUser = premiumsByMonth[month];
            rowData = {
                key: index,
                monthNumber: index + 1,
                dueDate: month,
                ...premiumsByUser,
            };
            tableData.push(rowData);
        }
    }

    useEffect(() => {
        if (!premiums && !getPolicyPremiumsPending && policyId) {
            dispatch(getPolicyPremiums(policyId));
        }
    }, [premiums, getPolicyPremiumsPending, policyId]);

    return (
        <div>
            <Row align="middle">
                <Col span={19}>
                    <Title level={4}>Premiums</Title>
                    <Paragraph style={{ color: colors.gray9 }}>
                        Hover <span style={{ fontWeight: 800 }}>bold</span>{" "}
                        columns for more information
                    </Paragraph>
                </Col>
            </Row>
            <Row>
                <Col span={24}>
                    <Table
                        // summary={(pageData: any) => {
                        //     console.log({ pageData });

                        //     return <div>total</div>;
                        // }}
                        scroll={{ x: "max-content" }}
                        columns={columns}
                        dataSource={tableData}
                        loading={getPolicyPremiumsPending}
                    />
                </Col>
            </Row>
        </div>
    );
}
