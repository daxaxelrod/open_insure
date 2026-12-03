import React from "react";
import { Tabs } from "antd";
import { Policy } from "../../../../redux/reducers/types/commonTypes";
import InvitesList from "../members/InvitesList";
import BoxWithTitleLine from "../../common/BoxWithTitleLine";

export default function PolicyMembershipSettings({
    policy,
}: {
    policy: Policy;
}) {
    return (
        <BoxWithTitleLine left title="Membership Settings" level={4}>
            <Tabs
                items={[
                    {
                        key: "1",
                        label: "invites",
                        children: <InvitesList policy={policy} />,
                    },
                ]}
            />
        </BoxWithTitleLine>
    );
}
