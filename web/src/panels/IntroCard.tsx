const STORAGE_KEY = "ic-intro-dismissed";

export function introIsOpen(): boolean {
  return localStorage.getItem(STORAGE_KEY) !== "1";
}

export function dismissIntro(): void {
  localStorage.setItem(STORAGE_KEY, "1");
}

type Props = {
  onDismiss: () => void;
};

export function IntroCard({ onDismiss }: Props) {
  return (
    <div className="intro" role="dialog" aria-label="Introduction">
      <p>
        Every street is coloured by the trip to the nearest place you pick: a hospital, a school, a park, a metro
        station, or a bus station. Pale is a short trip. Deep orange is a long one. A ward can have several hospitals
        and still be a long walk for the people who live there. Click a street to see that spot.
      </p>
      <button type="button" className="intro-ok" onClick={onDismiss}>
        Okay
      </button>
    </div>
  );
}
