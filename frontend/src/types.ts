export type LessonNode = { id:string; label:string; kind:string; ip:string; x:number; y:number }
export type LessonEdge = { source:string; target:string; label:string }
export type Lesson = { id:string; title:string; topic:string; difficulty:string; duration:string; color:string; mission:string; prediction:string; hints:string[]; nodes:LessonNode[]; edges:LessonEdge[] }
export type Session = { id:string; lesson_id:string; status:string; prediction:string; commands:{command:string;output:string;at:string}[]; hints:number; score:number; lesson:Lesson }
export type Progress = { lesson_id:string; topic:string; score:number; attempts:number }
