import { Flex, Typography } from "antd";
import React from "react";
import { User } from "../../../../redux/reducers/types/commonTypes";
import { LinkedinOutlined, TwitterOutlined } from "@ant-design/icons";
import colors from "../../../constants/colors";
import dayjs from "../../../utils/dayjs";
import { safeExternalUrl } from "../../../utils/urlUtils";

const { Title, Paragraph } = Typography;

export default function UserHeader({ user }: { user: User }) {
    const linkedinUrl = safeExternalUrl(user?.linkedin_url);
    const twitterUrl = safeExternalUrl(user?.twitter_url);
    return (
        <div
            style={{
                marginLeft: "2rem",
                minWidth: "10rem",
            }}
        >
            <Title style={{ marginBottom: ".25rem" }}>
                {user?.first_name} {user?.last_name}
            </Title>
            <Flex
                gap={10}
                style={{
                    backgroundColor: colors.gray1,
                    marginBottom: ".25rem",
                }}
            >
                {linkedinUrl ? (
                    <a
                        target="_blank"
                        rel="noopener noreferrer"
                        href={linkedinUrl}
                    >
                        <LinkedinOutlined style={{ color: colors.linkColor }} />
                    </a>
                ) : null}
                {twitterUrl ? (
                    <a
                        target="_blank"
                        rel="noopener noreferrer"
                        href={twitterUrl}
                    >
                        <TwitterOutlined style={{ color: colors.linkColor }} />
                    </a>
                ) : null}
            </Flex>
            <Paragraph
                style={{
                    color: colors.gray8,
                }}
            >
                Member for {dayjs(user?.created_at).fromNow(true)}
            </Paragraph>
        </div>
    );
}
