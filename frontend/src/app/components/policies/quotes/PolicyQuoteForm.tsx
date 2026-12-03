import React from "react";
import { Spin } from "antd";
import { Policy, Risk } from "../../../../redux/reducers/types/commonTypes";
import PolicyQuoteFormFactory from "./PolicyQuoteFormFactory";
import { useAppDispatch, useAppSelector } from "../../../../redux/hooks";
import PolicyAssetCoverageSelection from "./PolicyAssetCoverageSelection";
import { patchRisk } from "../../../../redux/actions/risk";

export default function PolicyQuoteForm({
    editable = true,
    policy,
    risk,
    closeDrawer,
}: {
    editable?: boolean;
    policy: Policy;
    risk: Risk | null;
    closeDrawer: () => void;
}) {
    const dispatch = useAppDispatch();
    const updateRisk = (values: any, fetchQuote?: boolean) => {
        if (!editable) {
            return;
        }
        if (risk) {
            dispatch(patchRisk(policy.id, risk?.id, values, fetchQuote));
        } else {
            console.log("Error: no risk");
        }
    };
    const riskPending = useAppSelector((state) => state.risk.modifyRiskPending);
    let availableInsuredAssetTypes: string[] = [];

    if (policy) {
        // copy before reversing: reverse() mutates in place, and this array
        // lives in the redux store, so the order used to flip on every render
        availableInsuredAssetTypes = [
            ...(policy.available_underlying_insured_types ?? []),
        ].reverse(); // nothing more than me wanting cell_phone to be first
    }

    const formLayout: any = {
        labelCol: {
            xs: { span: 5 },
            sm: { span: 4 },
        },
        wrapperCol: {
            xs: { span: 16 },
            sm: { span: 10 },
        },
    };

    return (
        <div>
            <Spin spinning={riskPending}>
                <PolicyAssetCoverageSelection
                    editable={editable}
                    types={availableInsuredAssetTypes}
                    risk={risk}
                    updateRisk={updateRisk}
                    formLayout={formLayout}
                />

                <PolicyQuoteFormFactory
                    editable={editable}
                    policy={policy}
                    risk={risk}
                    updateRisk={updateRisk}
                    formLayout={formLayout}
                    closeDrawer={closeDrawer}
                />
            </Spin>
        </div>
    );
}
