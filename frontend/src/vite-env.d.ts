/// <reference types="vite/client" />
/// <reference types="vite-plugin-svgr/client" />

interface ImportMetaEnv {
    readonly REACT_APP_BACKEND_URL?: string;
    readonly REACT_APP_G_TAG_ID?: string;
    readonly REACT_APP_CDN_URL?: string;
}

interface ImportMeta {
    readonly env: ImportMetaEnv;
}
