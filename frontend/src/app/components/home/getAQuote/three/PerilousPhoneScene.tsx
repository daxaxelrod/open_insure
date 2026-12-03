import React, { Suspense, useEffect, useRef, useState } from "react";
import { Canvas } from "@react-three/fiber";
import ModelLoader from "./models/ModelLoader";
import CellPhone from "./models/CellPhone";
import Hammer from "./models/Hammer";
import HitMeButton from "./HitMeButton";
import useIsTouchDevice from "../../../hooks/useIsTouchDevice";
import ScrollToNextButton from "./ScrollToNextButton";

// a scene with the phone at the center.
// when you hover, a hammer appears and smashes the phone with every click.
// each smash should play a sound and shake the camera a bit

const lockScroll = (e: TouchEvent) => {
    e.preventDefault();
};

export default function PerilousPhoneScene() {
    const [interacted, setInteracted] = useState(false);
    const isTouchDevice = useIsTouchDevice();
    const gl = useRef<HTMLDivElement | null>(null);

    useEffect(() => {
        // capture the node: gl.current is already null when the cleanup runs
        // on unmount, so the listener was never removed
        const node = gl.current;
        if (!isTouchDevice || !node) return;
        node.addEventListener("touchstart", lockScroll, { passive: false });
        return () => {
            node.removeEventListener("touchstart", lockScroll);
        };
    }, [isTouchDevice]);

    return (
        <div ref={gl}>
            <Canvas
                style={{
                    height: "650px",
                }}
                onMouseEnter={() => {
                    if (!interacted) setInteracted(true);
                }}
                onTouchStartCapture={() => {
                    if (!interacted) setInteracted(true);
                }}
                camera={{ position: [0, 0, 20] }}
            >
                <Suspense fallback={<ModelLoader />}>
                    <CellPhone />
                    <Hammer />
                </Suspense>
                {!interacted && <HitMeButton />}

                {/* three >= r155 uses physically-correct lighting; intensities are
                    scaled by PI and decay disabled to match the old legacy-lights look. */}
                <ambientLight intensity={5 * Math.PI} />
                <pointLight position={[5, 5, -5]} intensity={Math.PI} decay={0} />
                <pointLight position={[5, 5, 3]} intensity={Math.PI} decay={0} />
                <pointLight position={[-5, 5, 3]} intensity={Math.PI} decay={0} />
                <spotLight
                    position={[0, -10, 100]}
                    penumbra={1}
                    intensity={0.03 * Math.PI}
                    decay={0}
                />
            </Canvas>
            {isTouchDevice && interacted && (
                // needs to be outside the canvas
                <ScrollToNextButton nextId={"public-why-do-self-insurance"} />
            )}
        </div>
    );
}
