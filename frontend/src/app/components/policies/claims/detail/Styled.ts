import styled from "styled-components";
import colors from "../../../../constants/colors";

export const SideText = styled.div({
    fontSize: 12,
    color: colors.gray7,
});

export const CaptionText = styled.div({
    fontSize: 10,
    color: colors.gray7,
});

export const ClaimVotingBox = styled.div({
    display: "flex",
    flexDirection: "column",
    padding: ".75rem",
});

// `$top` is a transient prop so styled-components v6 doesn't forward it to the DOM.
export const ClaimMetaDataContainer = styled.div<{ $top: boolean }>(
    ({ $top }) => ({
        marginTop: $top ? "2rem" : 0,
    })
);
