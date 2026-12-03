// Central dayjs setup (replaces moment-timezone). Import `dayjs` from here so
// the plugins below are always registered before use.
import dayjs from "dayjs";
import advancedFormat from "dayjs/plugin/advancedFormat"; // "Do" format token
import customParseFormat from "dayjs/plugin/customParseFormat"; // dayjs(str, fmt)
import duration from "dayjs/plugin/duration";
import localizedFormat from "dayjs/plugin/localizedFormat"; // "LL" format token
import relativeTime from "dayjs/plugin/relativeTime"; // fromNow()

dayjs.extend(advancedFormat);
dayjs.extend(customParseFormat);
dayjs.extend(duration);
dayjs.extend(localizedFormat);
dayjs.extend(relativeTime);

export type { Dayjs } from "dayjs";
export default dayjs;
