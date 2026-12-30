# todo-tracker
A simple to-do tracker with basic text-editing functionality and the ability to archive completed tasks. Made with AI assistance. Probably only useful to me!

(Keep in mind that although I used AI to help me make the program, the documentation is fully hand-crafted by *me*.)

## Overview
### Who it's for
Keep in mind this obviously can't be used as a professional, collaborative task-tracking tool. There are probably enterprise solutions already suited to that.

Rather, this is geared towards the individual who may be struggling to stay on top of their to-dos and hasn't been satisfied with calendars or other to-do trackers. That has been the case with me, at least. I used to track my tasks in Quip, and tables in Quip had some neat features that I found helpful for staying on top of things, but when I was laid off I lost access to that. So I did my best to recreate that Quip table using Python and QT, and I added a couple extra bits of functionality as well.

Really I made this tracker just for me, but I figured it would be worth sharing in case others found it useful.

### What you can do with this tracker
* Create and delete tasks in a table.
* For each task, add a description and additional comments in text fields with basic formatting; set a priority with a drop-down; and set a deadline with a calendar widget.
* Sort tasks by date assigned or date of deadline.
* Quickly identify tasks with near due dates. Deadline date color changes to orange the day before due date, red the day of, and purple once past due.
* Mark task as completed.
* Archive completed tasks to another table so you can see the details of completed tasks without losing that data.set a category and a priority.
* Add a list of long-term interests and goals as a reminder of your longer term endeavors that may not be concrete enough to set as a task.
* Export your tasks to a CSV or ODF in case you want a way to look over what all you have done (or what all you have left to do).

Note also that basic formatting in the text fields is supported as well. This includes:
* Bold and italic text
* Bullets up to two levels
* Hyperlinks

### This tracker looks like a fancy table to me. Can't I just use Excel?
Yes, you certainly could. But there are additional functions and features that I was not sure of how to achieve with Excel. I started off doing it with Python with the help of Gemini, sort of experimentally, and as I made significant process I realized I would be totally fine with having it be a Python program rather than a special Excel sheet. And in case I did want my date to be in Excel, I added an "Export to CSV" feature to the tracker.

The tracker was born out of that history rather than out of the identification of some general need out there for a tracker like this.

## Setup
Once you've cloned the repo, create a Python venv and activate it. You can use pip to install the necessary Python packages, which include PyQt5.

Note that in Windows, you activate the venv by entering `cmd` in command prompt and then `.\todo_venv\Scripts\Activate.bat`.

### If desired, create an executable
To make the program easily available, you can create an executable and stick a shortcut to it on your desktop.

#### Windows
(Note: I don't recommend using WSL because the clipboard functionality doesn't work as well.)


With your venv still activated, in the command prompt run:
`pip install pyinstaller`

Then create an executable with
```
pyinstaller --noconsole --onedir todo_tracker.py
```

If you have an icon image you would like to use for the executable, you can add the `--icon="path\to\your\icon.ico"` tag to the above command.

The executable will be output to the directory `\dist\todo-tracker\todo-tracker.exe`

Note that the program data (a JSON file) will be created once you run the program the first time.

#### Linux
With your venv still activated, run:
`pip install pyinstaller`

Then create an executable with
```
pyinstaller --noconsole --onedir todo_tracker.py
```

If you have an icon image you would like to use for the executable, you can add the `--icon="path/to/your/icon.ico"` tag to the above command.

The executable will be output to the directory `dist/todo_tracker/todo_tracker`

Note that the program data (a JSON file) will be created once you run the program the first time.

### .gitignore

Might want to add these to a .gitignore
```
.gitignore
todo_venv
dist
build
todo_data.json
todo_tracker.spec
```


# Usage Guide

## To-Do Tasks
Tasks are created, updated, and marked as completed within the "To-Do" tab of the tracker.

The general flow with a task is that the user
1. Creates a task
2. Describes it in the "Tasks/Subtasks" column
3. Sets a priority (if desired) of low, medium, or high
4. Sets a deadline (if desired)
5. Writes updates and comments towards the task as they make progress towards it.
6. Finally, marks the task as completed.

The user can also categorize the task with the "Category" row, though I eventually mean for this to be a drop-down that the user can add to.

### Adding and deleting tasks
In the To-Do tab, the "Add New Task" button adds a new row to the bottom of the table. The "Date Assigned" gets filled in automatically.

To delete the task, right click into the row and select the "Delete Row" option. For now, there is no undo button if you delete a row.

### Task text -- naming tasks and adding updates or comments
The cells of the "Tasks/Subtasks" and "Updates/Columns" rows are text fields. The "Tasks/Subtasks" column is for describing the general nature of the task (and any additional information, which you might add with bullets)

The "Updates/Comments" column is where you can add new information as you make progress towards the task. Personally I usually start off a new line with the current date if I want to describe some update.

Note that text fields support the following formatting:
* Bold text
* Italicized text
* Bullets up to two levels (so first bullet and sub-bullet)
* Hyperlink

Formatting can be removed by highlighting text to select it, right-clicking, and selecting "Remove Formatting" in the menu.

If the text is bigger than the cell height, text can be scrolled. Or you can change the height of the row by clicking and dragging the edge of the cell where the row number is.

### Sorting tasks
Tasks in the "To-Do" tab can be sorted by date assigned or by deadline date. To sort tasks by date assigned:
* Click on the "Date Assigned" table header to sort tasks from oldest to most recent.
* Click again to sort tasks from most recent to oldest.
* Click again to restore tasks to default order (which will typically be oldest to most recent anyways).

To sort tasks by deadline date:
* Click on the "Deadline?" table header to sort tasks from oldest to farthest in the future. Tasks without a deadline will follow at the end.
* Click again to sort tasks from farthest in the future to oldest. Tasks without a deadline will follow at the end still.
* Click again to restore tasks to default order.

### Task deadlines
Task deadlines can be added by double-clicking the task's date cell and selecting the date in the calendar picker.

If a deadline date is set for the task, the deadline text color will change as the deadline approaches.

* The day before the task is due, the deadline text changes to <span style="color:orange">orange</span>.
* The day the task is due, the deadline text changes to <span style="color:red">red</span>.
* Once the task is past due, the deadline text becomes <span style="color:#BF77F6">purple</span>.

### Completing tasks
Tasks can be marked as completed with the checkbox in the "Completed?" column. The rows of completed tasks are distinguished in color from non-completed tasks.

Completed tasks can be archived with the "Archive Completed" button.

## Task Archive
The idea of the task archive is to have a place to store completed tasks, and the information related to their progress and completion, rather than obliterating tasks completely. This gives you a place to review what you did for the task in case you want to reference that history later -- generally that information would be written out in the "Updates/Comments" column of the task.

All completed tasks under the "To-Do" tab can be archived with the "Archive Completed" button.

The task archive can be viewed under the Archive tab. Note that for the time being an archived task cannot be unarchived.

Archived tasks are included in exports.

## Long-Term Interests
This tab is a bit more experimental, but it's meant to keep track of general goals and other interests that might not have concrete steps but are still useful guides nonetheless.

You can add an interest with the "Add Interest" button, you can add comments, and you can also set whether the interest or goal is currently active or inactive (basically, whether you are pursuing it currently or not).

Long-term interests are included in exports, but they cannot be archived, only deleted.

## Exports
You may find that you want to export all data to a file. The tracker lets you export to ODF and CSV files. But it's kind of buggy, so watch out.

ODF export creates an ODF file listing all tasks and categorizing them into "To Do" and "Completed" sections. Formatting is preserved except for hyperlinks (for some reason). The ODF export can be useful if you want to create a printed record of your upcoming and completed work -- that's mainly how I see it.

CSV export creates a CSV file listing all tasks and their data, with an additional column (not seen in the ODF export) that lists the task status as either "To-Do" or "Archived". I find the CSV export feature to be less useful to me, personally.

## Data storage and back-ups
Data is stored in `todo-tracker\dist\todo-tracker\todo_data.json`. Unfortunately view information, like formatting and color, are stored as part of that data, whereas that should have been taken care of elsewhere. But perhaps eventually I'll get to that.

You can create back-ups of this data with the "Save Back-Up" button. Back-ups are copies of todo_data.json that get saved to `todo-tracker\dist\todo-tracker\backups`.

## Limitations of the tracker
There are *plenty*.
* View data is stored in the table data itself (todo_data.json). After a while, this does start to slow down a couple operations, particularly the operation of switching between light and dark mode. I think what's going on when switching is that the program has to go through every cell and modify its colors and all that, which ends up being rather demanding.
* The CSV export is kind of buggy.
* The category column ought to have drop-downs and be sortable by category, but right now it's just a text field and is not sortable. Though personally I have not made much use of categories.
* Archived tasks cannot be unarchived.
* Data is stored locally, so you likely cannot access the tracker remotely.
* The tracker is meant just for desktop use.