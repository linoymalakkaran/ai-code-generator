import "./App.css";

import { Route, Routes } from "react-router-dom";

import CreateRoute from "./screens/Create";
import NewScreen from "./screens/New";
import styles from "./App.module.scss";

const App: React.FC = () => {
  return (
    <div className={`${styles.container} dark bg-background`}>
      {/* <Header /> */}
      <div className={styles.contentContainer}>
        <Routes>
          <Route path="/" element={<NewScreen />} />
          <Route path="/create" element={<CreateRoute />} />
        </Routes>
      </div>
    </div>
  );
};

export default App;
