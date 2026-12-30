import { useState } from "react";
import { api, formData } from "./api.js";

export default function Comments({ taskId }) {
  const [list, setList] = useState(null); // null means closed
  const url = `/tasks/${taskId}/comments`;
  const load = () => api(url).then(setList).catch((e) => alert(e.message));

  function add(e) {
    e.preventDefault();
    const form = e.target;
    api(url, "POST", formData(e)).then(() => { form.reset(); load(); }).catch((err) => alert(err.message));
  }

  return (
    <div>
      <button onClick={() => (list ? setList(null) : load())}>Comments</button>
      {list && (
        <>
          {list.map((c) => <p key={c.id}><b>{c.name}:</b> {c.body}</p>)}
          <form className="row" onSubmit={add}>
            <input name="body" placeholder="Comment, use @username" required maxLength="500" />
            <button>Send</button>
          </form>
        </>
      )}
    </div>
  );
}