import { useEffect, useRef } from 'react'
import { Terminal as XTerm } from '@xterm/xterm'

export default function Terminal({onCommand}:{onCommand:(command:string)=>Promise<string>}) {
  const mount = useRef<HTMLDivElement>(null)
  const command = useRef('')
  const handler = useRef(onCommand)
  handler.current = onCommand
  useEffect(() => {
    if (!mount.current) return
    const term = new XTerm({fontFamily:'"JetBrains Mono", "SFMono-Regular", monospace',fontSize:13,cursorBlink:true,theme:{background:'#090c0f',foreground:'#c8d5ce',cursor:'#62e6c3',green:'#62e6c3',brightBlack:'#52605a'},rows:12,convertEol:true})
    term.open(mount.current)
    term.writeln('\x1b[38;2;98;230;195mNetMentor lab shell\x1b[0m  ·  type help to see available tools')
    term.write('\r\n\x1b[38;2;98;230;195mlearner@lab\x1b[0m:\x1b[38;2;125;167;255m~\x1b[0m$ ')
    const disposable = term.onData(async data => {
      if (data === '\r') {
        const raw = command.current.trim(); command.current = ''; term.write('\r\n')
        if (raw === 'clear') term.clear()
        else if (raw) { const output = await handler.current(raw); term.writeln(output.replaceAll('\n','\r\n')) }
        term.write('\x1b[38;2;98;230;195mlearner@lab\x1b[0m:\x1b[38;2;125;167;255m~\x1b[0m$ ')
      } else if (data === '\u007f') {
        if (command.current.length) { command.current = command.current.slice(0,-1); term.write('\b \b') }
      } else if (data >= ' ') { command.current += data; term.write(data) }
    })
    return () => { disposable.dispose(); term.dispose() }
  }, [])
  return <div className="terminal" ref={mount}/>
}
