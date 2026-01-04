
import { useMemo } from 'react';
import {
    useReactTable,
    getCoreRowModel,
    flexRender,
    getSortedRowModel,
    SortingState
} from '@tanstack/react-table';
import React from 'react';
import clsx from 'clsx';

interface NonTypeSafeProps {
    data: any[][];
    columns: string[];
    testColumns: Set<number>;
    allocations: Record<string, any>;
    onContextMenu: (e: React.MouseEvent, cell: { row: number, col: number }) => void;
}

export default function DashboardTable({ data, columns, testColumns, allocations, onContextMenu }: NonTypeSafeProps) {
    const [sorting, setSorting] = React.useState<SortingState>([]);

    // Convert split orient data to objects for tanstack table (or just use indices)
    // Actually, TanStack table works best with array of objects.
    // Let's wrap our array of arrays.

    const tableData = useMemo(() => {
        return data.map((row, idx) => ({
            _raw: row,
            _rowIndex: idx,
            ...row.reduce((acc: any, val: any, i: number) => {
                acc[`col_${i}`] = val;
                return acc;
            }, {})
        }));
    }, [data]);

    const tableColumns = useMemo(() => {
        return columns.map((colName, i) => ({
            accessorKey: `col_${i}`,
            header: colName,
            cell: (info: any) => {
                const val = info.getValue();
                const rowIdx = info.row.original._rowIndex;
                const colIdx = i;

                // Check allocation
                const alloc = allocations[`${rowIdx},${colIdx}`];
                const isTest = testColumns.has(colIdx);

                let cellClass = "p-2 truncate text-sm text-gray-700";
                let style = {};

                if (alloc) {
                    const status = alloc.status.toLowerCase();
                    if (status === 'completed') {
                        style = { color: '#3D20D0', fontWeight: 'bold' };
                    } else if (status === 'allocated') {
                        style = { color: '#00B0F0', fontWeight: 'bold' };
                    }
                }

                return (
                    <div
                        className={cellClass}
                        style={style}
                        title={alloc ? `Analyst: ${alloc.analyst}\nDate: ${alloc.date}` : val}
                        onContextMenu={(e) => {
                            onContextMenu(e, { row: rowIdx, col: colIdx });
                        }}
                    >
                        {val}
                    </div>
                );
            }
        }));
    }, [columns, allocations, testColumns]);

    const table = useReactTable({
        data: tableData,
        columns: tableColumns,
        state: {
            sorting,
        },
        onSortingChange: setSorting,
        getCoreRowModel: getCoreRowModel(),
        getSortedRowModel: getSortedRowModel(),
    });

    // Row Background Color Logic
    const getRowColor = (rowObj: any) => {
        // We need to look up Status column value
        // We don't know index of "Status" easily unless we scan columns prop.
        const statusColIdx = columns.findIndex(c => c.toLowerCase() === 'status');
        if (statusColIdx === -1) return '';

        const status = rowObj._raw[statusColIdx]?.toString().toLowerCase();

        if (status === 'under analysis') return 'bg-yellow-100 hover:bg-yellow-200';
        if (status === 'completed') return 'bg-green-100 hover:bg-green-200';
        return 'hover:bg-gray-50';
    };

    return (
        <div className="flex-1 overflow-auto">
            <table className="w-full border-collapse min-w-max">
                <thead className="sticky top-0 bg-gray-50 z-10 shadow-sm">
                    {table.getHeaderGroups().map(headerGroup => (
                        <tr key={headerGroup.id}>
                            {headerGroup.headers.map(header => (
                                <th
                                    key={header.id}
                                    className="text-left px-3 py-3 text-xs font-bold text-gray-500 uppercase tracking-wider border-b border-gray-200 bg-gray-50 cursor-pointer select-none hover:bg-gray-100"
                                    onClick={header.column.getToggleSortingHandler()}
                                >
                                    <div className="flex items-center gap-1">
                                        {flexRender(header.column.columnDef.header, header.getContext())}
                                        {{
                                            asc: ' 🔼',
                                            desc: ' 🔽',
                                        }[header.column.getIsSorted() as string] ?? null}
                                    </div>
                                </th>
                            ))}
                        </tr>
                    ))}
                </thead>
                <tbody className="divide-y divide-gray-100 bg-white">
                    {table.getRowModel().rows.map(row => (
                        <tr key={row.id} className={clsx("transition-colors", getRowColor(row.original))}>
                            {row.getVisibleCells().map(cell => (
                                <td key={cell.id} className="border-r border-gray-100 last:border-0">
                                    {flexRender(cell.column.columnDef.cell, cell.getContext())}
                                </td>
                            ))}
                        </tr>
                    ))}
                </tbody>
            </table>
        </div>
    );
}
