import {
    configureStore,
    ThunkAction,
    Action,
    combineReducers,
} from "@reduxjs/toolkit";
import authReducer from "./reducers/authReducer";
import policiesReducer from "./reducers/policiesReducer";
import riskReducer from "./reducers/riskReducer";
import podsReducer from "./reducers/podsReducer";
import {
    persistReducer,
    FLUSH,
    REHYDRATE,
    PAUSE,
    PERSIST,
    PURGE,
    REGISTER,
} from "redux-persist";
import storage from "redux-persist/lib/storage";
import premiumsReducer from "./reducers/premiumsReducer";
import claimsReducer from "./reducers/claimsReducer";
import usersReducer from "./reducers/usersReducer";
import uiReducer from "./reducers/uiReducer";
import actuaryReducer from "./reducers/actuaryReducer";
import { LOGOUT } from "./actions/types";

const persistConfig = {
    key: "root",
    storage,
    whitelist: [
        "auth",
        "pods",
        "policies",
        "risk",
        "premiums",
        "claims",
        "users",
    ],
};

const authPersistConfig = {
    key: "auth",
    storage,
    blacklist: ["loginPending", "registerPending"],
};

const reducers = combineReducers({
    auth: persistReducer(authPersistConfig, authReducer),
    pods: podsReducer,
    policies: policiesReducer,
    risk: riskReducer,
    premiums: premiumsReducer,
    claims: claimsReducer,
    users: usersReducer,
    ui: uiReducer,
    actuary: actuaryReducer,
});

// On logout, reset every slice (not just auth) so the previous user's
// policies/claims/premiums aren't left in persisted localStorage or shown to
// the next user. persistReducer re-attaches its own `_persist` marker; auth
// handles LOGOUT itself (it has its own nested persist config).
export const rootReducer: typeof reducers = (state, action) =>
    reducers(
        action.type === LOGOUT && state ? ({ auth: state.auth } as any) : state,
        action
    );

const persistedReducer = persistReducer(persistConfig, rootReducer);

export const store = configureStore({
    reducer: persistedReducer,
    devTools: !import.meta.env.PROD,
    middleware: (getDefaultMiddleware) =>
        getDefaultMiddleware({
            serializableCheck: {
                ignoredActions: [
                    FLUSH,
                    REHYDRATE,
                    PAUSE,
                    PERSIST,
                    PURGE,
                    REGISTER,
                ],
            },
        }),
});

export type AppDispatch = typeof store.dispatch;
export type RootState = ReturnType<typeof store.getState>;
export type AppThunk<ReturnType = void> = ThunkAction<
    ReturnType,
    RootState,
    unknown,
    Action<string>
>;
