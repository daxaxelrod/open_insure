import { useEffect } from "react";
import ReactGA from "react-ga4";
import { useLocation } from "react-router-dom";

const G_TAG_ID = import.meta.env.REACT_APP_G_TAG_ID;

export default function usePageTracking() {
    const location = useLocation();

    // Analytics is optional: without a tag ID, react-ga4 throws and blanks the app.
    useEffect(() => {
        if (G_TAG_ID) ReactGA.initialize(G_TAG_ID, {});
    }, []);

    useEffect(() => {
        if (!G_TAG_ID) return;
        ReactGA.send({
            hitType: "pageview",
            page: window.location.pathname + window.location.search,
        });
    }, [location]);
}
