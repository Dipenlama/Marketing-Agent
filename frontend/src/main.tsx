import React from "react";
import ReactDOM from "react-dom/client";

import { App } from "./app/App";
import "./presentation/styles/global.css";
import "./presentation/styles/postflight.css";

ReactDOM.createRoot(document.getElementById("root") as HTMLElement).render(
  <React.StrictMode>
    <App />
  </React.StrictMode>
);
