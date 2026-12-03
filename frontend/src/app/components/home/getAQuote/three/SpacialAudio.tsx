import { useLoader, useThree } from "@react-three/fiber";
import {
    forwardRef,
    useEffect,
    useImperativeHandle,
    useRef,
    useState,
} from "react";
import { AudioLoader, PositionalAudio, AudioListener } from "three";
import useIsTouchDevice from "../../../hooks/useIsTouchDevice";

export default forwardRef(function SpacialAudio(
    {
        url,
        refDistance,
        volumeOverride,
    }: {
        url: string;
        refDistance: number;
        volumeOverride?: number;
    },
    ref
) {
    const isTouchDevice = useIsTouchDevice();
    const sound = useRef<PositionalAudio | null>(null);
    const { camera } = useThree();
    const [listener] = useState(() => new AudioListener());
    const buffer = useLoader(AudioLoader, url);

    const playSound = () => {
        if (sound.current && !isTouchDevice) {
            if (sound.current.isPlaying) {
                sound.current.stop();
            }

            sound.current.setBuffer(buffer);
            sound.current.setRefDistance(refDistance > 0 ? refDistance : 1);
            if (volumeOverride) {
                sound.current.setVolume(volumeOverride);
            }

            sound.current.setLoop(false);
            sound.current.play();
        } else {
            const audioElement = new Audio(url);
            // play() rejects when the browser blocks autoplay; that's fine here
            audioElement.play().catch(() => {});
        }
    };

    useImperativeHandle(ref, () => ({
        playSound,
    }));

    useEffect(() => {
        camera.add(listener);
        return () => {
            camera.remove(listener);
        };
    }, [camera, listener]);

    return <positionalAudio ref={sound} args={[listener]} />;
});
